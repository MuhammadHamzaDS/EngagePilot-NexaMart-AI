"""Verified-customer capabilities for the EngagePilot service connector.

Only the private service-authenticated API may call this dispatcher. The
customer is resolved from the trusted ID supplied by EngagePilot's verified
session, and every queryset enforces ownership again inside Django.
"""
from decimal import Decimal
from types import SimpleNamespace

from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import NotFound

from apps.carts.models import CartItem, Cart
from apps.carts.serializers import CartItemSerializer
from apps.coupons.serializers import CustomerCouponSerializer
from apps.coupons.services import get_coupon_discount
from apps.coupons.views import get_available_coupon_queryset
from apps.orders.models import Address, Order
from apps.orders.serializers import AddressSerializer, OrderSerializer, CheckoutSerializer
from apps.orders.services import create_order_from_cart
from apps.shipping_rates.models import ShippingMethod
from apps.shipping_rates.services import get_shipping_rate, calculate_shipping_quote
from apps.store_settings.services import get_enabled_payment_methods
from apps.orders.views import get_order_queryset
from apps.products.models import Product
from apps.returns.serializers import ReturnCreateSerializer, ReturnRequestSerializer
from apps.returns.services import cancel_return_request
from apps.returns.views import get_return_queryset
from apps.shipments.serializers import ShipmentSerializer
from apps.shipments.views import get_shipment_queryset
from apps.tickets.serializers import TicketCreateSerializer, TicketDetailSerializer, TicketListSerializer, TicketReplySerializer
from apps.tickets.services import add_ticket_message, close_ticket_by_customer
from apps.tickets.views import get_ticket_queryset
from apps.wishlists.models import WishlistItem
from apps.wishlists.serializers import WishlistItemSerializer
from apps.wishlists.services import add_product_to_wishlist, move_wishlist_item_to_cart

from .services import resolve_customer, serialize_cart
from .models import AgentCheckoutReceipt


# Do not accept arbitrary model, method, URL, user, or permission names from AI.
CUSTOMER_ACTIONS = frozenset({
    "wishlist.list", "wishlist.add", "wishlist.remove", "wishlist.check", "wishlist.move_to_cart",
    "addresses.list", "addresses.add", "addresses.update", "addresses.delete",
    "coupons.list", "coupons.validate", "shipments.list", "shipments.track",
    "returns.list", "returns.create", "returns.cancel",
    "tickets.list", "tickets.create", "tickets.get", "tickets.reply", "tickets.close",
    "checkout.place", "checkout.quote", "shipping.methods",
})


def required_string(args, name, *, max_length=255):
    value = args.get(name)
    if not isinstance(value, str) or not value.strip() or len(value) > max_length:
        raise serializers.ValidationError({name: f"A valid {name} is required."})
    return value.strip()


def optional_limit(args):
    limit = args.get("limit", 10)
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 25:
        raise serializers.ValidationError({"limit": "Limit must be between 1 and 25."})
    return limit


def requested_product(args, *, active_only=True):
    """Find an exact SKU/name first, then unambiguous keyword matches.

    A phrase such as 'JBL headphone' matches the name 'JBL Tune ... Headphones'.
    If two or more products match, never guess which one to change.
    """
    reference = required_string(args, "product_reference")
    queryset = Product.objects.all()
    if active_only:
        queryset = queryset.filter(is_active=True, category__is_active=True)

    if reference.startswith("product:"):
        raw_pk = reference.split(":", 1)[1]
        if not raw_pk.isdecimal():
            raise serializers.ValidationError({"product_reference": "Invalid product reference."})
        matches = queryset.filter(pk=int(raw_pk))
    elif reference.isdecimal():
        matches = queryset.filter(pk=int(reference))
    else:
        matches = queryset.filter(Q(name__iexact=reference) | Q(sku__iexact=reference))
        if not matches.exists():
            # All significant words must occur in the same product name.
            # __icontains also handles 'headphone' -> 'headphones'.
            terms = list(dict.fromkeys(reference.split()))
            if not 2 <= len(terms) <= 12 or any(len(term) < 2 for term in terms):
                raise NotFound("No product matches. Try a longer name or an exact SKU.")
            matches = queryset
            for term in terms:
                matches = matches.filter(name__icontains=term)

    candidates = list(matches.distinct()[:2])
    if not candidates:
        raise NotFound("No matching active product found. Try an exact product name or SKU.")
    if len(candidates) > 1:
        raise serializers.ValidationError({
            "product_reference": "Multiple products match. Please specify the full product name or SKU."
        })
    return candidates[0]


def requested_wishlist_item(customer, args):
    product = requested_product(args, active_only=False)
    item = WishlistItem.objects.filter(customer=customer, product=product).first()
    if item is None:
        raise NotFound("This product is not in your wishlist.")
    return item


def requested_object(qs, field, args):
    reference = required_string(args, field)
    obj = qs.filter(**{field: reference}).first()
    if obj is None:
        raise NotFound("No matching record was found in your account.")
    return obj


def fake_request(customer):
    # Existing DRF serializers use context['request'].user to enforce ownership.
    # This object is never used as an authentication substitute; the service
    # endpoint already authenticated and resolve_customer() verified the actor.
    return SimpleNamespace(user=customer)


def _quoted_discount(customer, quote, code):
    if not code:
        return Decimal("0.00")
    if not isinstance(code, str) or len(code) > 50:
        raise serializers.ValidationError({"coupon_code": "Invalid coupon."})
    _, amount = get_coupon_discount(code=code.strip().upper(), customer=customer,
                                    subtotal=quote["subtotal"], lock=False)
    return amount


def execute_customer_action(*, verified_customer_id, action, arguments):
    if action not in CUSTOMER_ACTIONS:
        raise serializers.ValidationError({"action": "Unsupported customer action."})
    if not isinstance(arguments, dict):
        raise serializers.ValidationError({"arguments": "An object is required."})
    if any(key in arguments for key in ("customer_id", "verified_customer_id", "requester_type", "identity_source")):
        raise serializers.ValidationError({"arguments": "Customer identity must never be supplied in action arguments."})

    customer = resolve_customer(verified_customer_id)
    request = fake_request(customer)

    if action == "wishlist.list":
        items = WishlistItem.objects.filter(customer=customer).select_related("product", "product__category").prefetch_related("product__images")[:optional_limit(arguments)]
        return {"items": WishlistItemSerializer(items, many=True).data, "message": "Wishlist retrieved."}
    if action == "wishlist.check":
        product = requested_product(arguments, active_only=False)
        return {"exists": WishlistItem.objects.filter(customer=customer, product=product).exists(), "product_name": product.name, "message": "Wishlist checked."}
    if action == "wishlist.add":
        product = requested_product(arguments)
        item, created = add_product_to_wishlist(customer=customer, product=product)
        item = WishlistItem.objects.select_related("product", "product__category").prefetch_related("product__images").get(pk=item.pk)
        return {"message": "Product added to wishlist." if created else "Product already in wishlist.", "item": WishlistItemSerializer(item).data}
    if action == "wishlist.remove":
        item = requested_wishlist_item(customer, arguments)
        item.delete()
        return {"message": "Product removed from wishlist."}
    if action == "wishlist.move_to_cart":
        item = requested_wishlist_item(customer, arguments)
        quantity = arguments.get("quantity", 1)
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 20:
            raise serializers.ValidationError({"quantity": "Quantity must be between 1 and 20."})
        cart_item = move_wishlist_item_to_cart(wishlist_item=item, customer=customer, quantity=quantity)
        return {"message": "Product moved from wishlist to cart.", "cart_item": CartItemSerializer(cart_item).data}

    if action in {"shipping.methods", "checkout.quote"}:
        address_id = arguments.get("address_id")
        if isinstance(address_id, bool) or not str(address_id).isdecimal():
            raise serializers.ValidationError({"address_id": "Select a saved address ID from addresses.list."})
        address = Address.objects.filter(pk=int(address_id), user=customer).first()
        if address is None:
            raise NotFound("Address not found in your account.")
        if action == "shipping.methods":
            methods = []
            for method in ShippingMethod.objects.filter(is_active=True).order_by("display_order", "id"):
                try:
                    rate = get_shipping_rate(address=address, method_code=method.code)
                except serializers.ValidationError:
                    continue
                methods.append({"code": method.code, "name": method.name,
                                "shipping_fee": str(rate.charge), "cod_available": rate.cod_available,
                                "free_shipping_threshold": str(rate.free_shipping_threshold) if rate.free_shipping_threshold is not None else None})
            return {"message": "Available shipping options for your saved address.", "address_id": address.id, "methods": methods, "payment_methods": get_enabled_payment_methods()}
        payment_method = required_string(arguments, "payment_method", max_length=30)
        shipping_code = required_string(arguments, "shipping_method_code", max_length=50)
        if payment_method not in Order.PaymentMethod.values:
            raise serializers.ValidationError({"payment_method": "Select a supported payment method."})
        quote = calculate_shipping_quote(customer=customer, address=address, method_code=shipping_code,
                                         payment_method=payment_method)
        cart = Cart.objects.filter(user=customer).first()
        cart_data = serialize_cart(cart) if cart is not None else {"lines": []}
        address_snapshot = {key: getattr(address, key) for key in ("recipient_name", "phone_number", "address_line_1", "address_line_2", "city", "province", "postal_code", "country")}
        code = arguments.get("coupon_code", "")
        discount = _quoted_discount(customer, quote, code)
        total = max(quote["total_amount"] - discount, Decimal("0.00"))
        return {"coupon_code": (code or "").strip().upper(), "discount_amount": str(discount),
                "message": "Live cart shipping quote; final totals may change if cart or discounts change.",
                "address_id": address.id, "shipping_method_code": quote["method"].code,
                "payment_method": payment_method, "subtotal": str(quote["subtotal"]),
                "shipping_fee": str(quote["shipping_fee"]), "total_amount": str(total),
                "free_shipping_applied": quote["free_shipping_applied"], "address_snapshot": address_snapshot,
                "items": [{"product_title": line["product_title"], "quantity": line["quantity"]} for line in cart_data["lines"]],
                "cart_id": cart_data.get("cart_id"),
                "expected_lines": [{"line_id": line["line_id"], "quantity": line["quantity"]} for line in cart_data["lines"]]}

    if action == "checkout.place":
        # Called by the verified customer capability AFTER its high-risk
        # confirmation gate; never trust a user/AI-provided customer ID.
        idempotency_key = required_string(arguments, "idempotency_key", max_length=160)
        # A repeated confirmed execution must return the same order even if
        # its cart has already been cleared or the saved address was updated.
        prior = AgentCheckoutReceipt.objects.filter(
            customer=customer, idempotency_key=idempotency_key, order__isnull=False,
        ).select_related("order").first()
        if prior is not None:
            existing_order = get_order_queryset().get(pk=prior.order_id)
            return {"message": f"Order {existing_order.order_number} already placed.",
                    "order_number": existing_order.order_number,
                    "order": OrderSerializer(existing_order).data,
                    "already_processed": True}
        for field in ("address_id", "payment_method", "shipping_method_code"):
            if field not in arguments or arguments[field] in (None, ""):
                raise serializers.ValidationError({field: "Please select this field before placing an order."})
        serializer = CheckoutSerializer(data={k: v for k, v in arguments.items() if k != "idempotency_key"}, context={"request": request})
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        with transaction.atomic():
            receipt, created_receipt = AgentCheckoutReceipt.objects.select_for_update().get_or_create(
                customer=customer, idempotency_key=idempotency_key,
            )
            if receipt.order_id is None:
                cart = Cart.objects.select_for_update().filter(user=customer).first()
                if cart is None:
                    raise serializers.ValidationError({"cart": "Your cart is empty."})
                # Hold the cart item locks until the outer transaction commits.
                list(CartItem.objects.select_for_update().filter(cart=cart).values_list("pk", flat=True))
                current = serialize_cart(cart)
                trusted_lines = arguments.get("expected_lines")
                actual_lines = [{"line_id": line["line_id"], "quantity": line["quantity"]} for line in current["lines"]]
                if (not isinstance(trusted_lines, list) or not trusted_lines or
                    sorted(actual_lines, key=lambda x: x["line_id"]) != sorted(trusted_lines, key=lambda x: str(x.get("line_id")))):
                    raise serializers.ValidationError({"cart": "Cart items changed since confirmation. Review the order again."})
                if arguments.get("cart_id") != current["cart_id"]:
                    raise serializers.ValidationError({"cart": "Your cart was changed; please review checkout again."})
                locked_address = Address.objects.select_for_update().filter(pk=values["address"].pk, user=customer).first()
                if locked_address is None:
                    raise serializers.ValidationError({"address_id": "Delivery address is no longer available."})
                current_address = {key: getattr(locked_address, key) for key in ("recipient_name", "phone_number", "address_line_1", "address_line_2", "city", "province", "postal_code", "country")}
                if arguments.get("expected_address") != current_address:
                    raise serializers.ValidationError({"address_id": "Delivery address changed. Review the order again."})
                fresh_quote = calculate_shipping_quote(customer=customer, address=locked_address,
                            method_code=values.get("shipping_method_code", ""), payment_method=values["payment_method"])
                discount = _quoted_discount(customer, fresh_quote, values.get("coupon_code", ""))
                try:
                    totals_match = (max(fresh_quote["total_amount"] - discount, Decimal("0.00")) ==
                                    Decimal(str(arguments.get("expected_total_amount"))))
                except (ValueError, TypeError, ArithmeticError):
                    totals_match = False
                if not totals_match:
                    raise serializers.ValidationError({"total_amount": "Order total changed. Please review the new quote before confirming."})
                order = create_order_from_cart(
                    customer=customer, address=locked_address,
                    payment_method=values["payment_method"],
                    shipping_method_code=values.get("shipping_method_code", ""),
                    notes=values.get("notes", ""), coupon_code=values.get("coupon_code", ""),
                )
                if order.total_amount != Decimal(str(arguments["expected_total_amount"])):
                    raise serializers.ValidationError({"total_amount": "Order total changed. Review the new quote."})
                receipt.order = order
                receipt.save(update_fields=["order"])
            order = get_order_queryset().get(pk=receipt.order_id)
        return {"message": f"Order {order.order_number} placed successfully.",
                "order_number": order.order_number, "order": OrderSerializer(order).data,
                "already_processed": not created_receipt}

    if action == "addresses.list":
        addresses = Address.objects.filter(user=customer).order_by("-is_default", "-updated_at")[:optional_limit(arguments)]
        return {"addresses": AddressSerializer(addresses, many=True).data, "message": "Addresses retrieved."}
    if action == "addresses.add":
        fields = ("recipient_name", "phone_number", "address_line_1", "address_line_2", "city", "province", "postal_code", "country", "is_default")
        data = {k: arguments[k] for k in fields if k in arguments}
        serializer = AddressSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            obj = serializer.save()
        return {"message": "Delivery address saved.", "address": AddressSerializer(obj).data}
    if action in {"addresses.update", "addresses.delete"}:
        address_id = arguments.get("address_id")
        if isinstance(address_id, bool) or not str(address_id).isdecimal():
            raise serializers.ValidationError({"address_id": "A valid address ID is required. List addresses first."})
        obj = Address.objects.filter(pk=int(address_id), user=customer).first()
        if obj is None:
            raise NotFound("Delivery address not found in your account.")
        if action == "addresses.delete":
            with transaction.atomic():
                was_default = obj.is_default
                obj.delete()
                if was_default:
                    replacement = Address.objects.filter(user=customer).order_by("-updated_at").first()
                    if replacement:
                        replacement.is_default = True
                        replacement.save(update_fields=["is_default", "updated_at"])
            return {"message": "Delivery address deleted."}
        fields = ("recipient_name", "phone_number", "address_line_1", "address_line_2", "city", "province", "postal_code", "country", "is_default")
        data = {k: arguments[k] for k in fields if k in arguments}
        if not data:
            raise serializers.ValidationError({"arguments": "Specify at least one address field to update."})
        serializer = AddressSerializer(obj, data=data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            obj = serializer.save()
        return {"message": "Delivery address updated.", "address": AddressSerializer(obj).data}

    if action == "coupons.list":
        coupons = get_available_coupon_queryset(customer)[:optional_limit(arguments)]
        return {"coupons": CustomerCouponSerializer(coupons, many=True).data, "message": "Available coupons retrieved."}
    if action == "coupons.validate":
        code = required_string(arguments, "coupon_code", max_length=60)
        items = CartItem.objects.filter(cart__user=customer).select_related("product", "variant")
        if not items.exists():
            raise serializers.ValidationError({"cart": "Your cart is empty."})
        subtotal = sum((item.unit_price * item.quantity for item in items), Decimal("0.00"))
        coupon, discount = get_coupon_discount(code=code, customer=customer, subtotal=subtotal, lock=False)
        return {"message": "Coupon is valid for this cart.", "code": coupon.code, "subtotal": str(subtotal), "discount_amount": str(discount), "total_after_discount": str(max(subtotal - discount, Decimal("0.00")))}

    if action in {"shipments.list", "shipments.track"}:
        qs = get_shipment_queryset().filter(order__customer=customer)
        if action == "shipments.list":
            shipments = qs[:optional_limit(arguments)]
            return {"shipments": ShipmentSerializer(shipments, many=True).data, "message": "Shipments retrieved."}
        shipment_number = arguments.get("shipment_number")
        order_number = arguments.get("order_number")
        if isinstance(shipment_number, str) and shipment_number.strip():
            shipment = qs.filter(shipment_number__iexact=shipment_number.strip()).first()
        elif isinstance(order_number, str) and order_number.strip():
            shipment = qs.filter(order__order_number__iexact=order_number.strip()).first()
        else:
            raise serializers.ValidationError({"shipment_number": "Specify a shipment or order number, or list shipments first."})
        if not shipment:
            raise NotFound("Shipment not found in your account.")
        return {"shipment": ShipmentSerializer(shipment).data, "message": "Shipment tracking retrieved."}

    if action == "returns.list":
        records = get_return_queryset().filter(customer=customer)[:optional_limit(arguments)]
        return {"returns": ReturnRequestSerializer(records, many=True).data, "message": "Return requests retrieved."}
    if action == "returns.create":
        order_number = required_string(arguments, "order_number")
        order = Order.objects.filter(customer=customer, order_number__iexact=order_number).first()
        if not order:
            raise NotFound("Order not found in your account.")
        # Existing EngagePilot orders.list returns namespaced order-item IDs.
        # Convert only that exact trusted shape; the serializer still validates
        # that each selected item belongs to the customer's delivered order.
        raw_items = arguments.get("items", [])
        if not isinstance(raw_items, list) or not raw_items or len(raw_items) > 30:
            raise serializers.ValidationError({"items": "Select one or more ordered items (max 30)."})
        selected_items = []
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise serializers.ValidationError({"items": "Invalid order item selection."})
            item_id = raw.get("order_item_id")
            if isinstance(item_id, str) and item_id.startswith("order-item:"):
                item_id = item_id[len("order-item:"):]
            if isinstance(item_id, bool) or not str(item_id).isdecimal():
                raise serializers.ValidationError({"items": "A real order item ID is required."})
            selected_items.append({"order_item_id": int(item_id), "quantity": raw.get("quantity")})
        serializer = ReturnCreateSerializer(data={
            "order_id": order.pk, "reason": arguments.get("reason"),
            "details": arguments.get("details", ""), "items": selected_items,
        }, context={"request": request})
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        obj = get_return_queryset().get(pk=obj.pk)
        return {"message": "Return request submitted.", "return_request": ReturnRequestSerializer(obj).data}
    if action == "returns.cancel":
        obj = requested_object(get_return_queryset().filter(customer=customer), "return_number", arguments)
        obj = cancel_return_request(return_request=obj)
        return {"message": "Return request cancelled.", "return_request": ReturnRequestSerializer(obj).data}

    if action == "tickets.list":
        items = get_ticket_queryset().filter(customer=customer)[:optional_limit(arguments)]
        return {"tickets": TicketListSerializer(items, many=True).data, "message": "Support tickets retrieved."}
    if action == "tickets.get":
        ticket = requested_object(get_ticket_queryset().filter(customer=customer), "ticket_number", arguments)
        return {"ticket": TicketDetailSerializer(ticket, context={"request": request}).data,
                "message": "Support ticket retrieved."}
    if action == "tickets.create":
        fields = ("category", "priority", "subject", "order_id", "product_id", "message")
        data = {k: arguments[k] for k in fields if k in arguments}
        # The customer-facing serializer's order queryset is ownership-scoped.
        serializer = TicketCreateSerializer(data=data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        obj = get_ticket_queryset().get(pk=obj.pk)
        return {"message": "Support ticket created.", "ticket": TicketDetailSerializer(obj, context={"request": request}).data}
    if action in {"tickets.reply", "tickets.close"}:
        obj = requested_object(get_ticket_queryset().filter(customer=customer), "ticket_number", arguments)
        if action == "tickets.reply":
            serializer = TicketReplySerializer(data={"body": arguments.get("body")})
            serializer.is_valid(raise_exception=True)
            obj = add_ticket_message(ticket=obj, sender=customer, body=serializer.validated_data["body"])
            msg = "Reply sent to support ticket."
        else:
            obj = close_ticket_by_customer(ticket=obj)
            msg = "Support ticket closed."
        obj = get_ticket_queryset().get(pk=obj.pk)
        return {"message": msg, "ticket": TicketDetailSerializer(obj, context={"request": request}).data}

    raise AssertionError("Unreachable action")
