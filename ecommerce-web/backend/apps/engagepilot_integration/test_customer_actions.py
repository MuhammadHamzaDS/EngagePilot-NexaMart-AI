"""Integration tests for service-auth and cross-account isolation.

Run from backend with: python manage.py test apps.engagepilot_integration
"""
from decimal import Decimal
from uuid import uuid4

from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.products.models import Category, Product


@override_settings(ENGAGEPILOT_API_TOKEN="fake-test-service-secret", ENGAGEPILOT_WHATSAPP_NOTIFY_ENABLED=False)
class CustomerActionIntegrationTests(APITestCase):
    def setUp(self):
        self.url = reverse("engagepilot_integration:customer-action")
        self.headers = {
            "HTTP_AUTHORIZATION": "Bearer fake-test-service-secret",
            "HTTP_X_ENGAGEPILOT_CONNECTION_ID": str(uuid4()),
        }
        self.alice = User.objects.create_user(username="alice-test", email="alice-test@example.test", password="Alice1234test")
        self.bob = User.objects.create_user(username="bob-test", email="bob-test@example.test", password="Bob1234test")
        category = Category.objects.create(name="Test electronics")
        self.product = Product.objects.create(
            category=category, name="Integration Headphones", sku="EP-ACTIONS-101",
            description="For integration tests", price=Decimal("99.00"), stock=6, is_active=True,
        )

    def call_action(self, customer, action, arguments=None, **extra):
        return self.client.post(
            self.url, {"verified_customer_id": f"customer:{customer.pk}", "action": action, "arguments": arguments or {}},
            format="json", **{**self.headers, **extra}
        )

    def test_missing_service_token_is_rejected(self):
        response = self.client.post(self.url, {"verified_customer_id": f"customer:{self.alice.pk}", "action": "wishlist.list"}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_wishlist_add_check_remove(self):
        reference = {"product_reference": self.product.sku}
        result = self.call_action(self.alice, "wishlist.add", reference)
        self.assertEqual(result.status_code, 200, result.data)
        self.assertTrue(self.call_action(self.alice, "wishlist.check", reference).data["exists"])
        self.assertFalse(self.call_action(self.bob, "wishlist.check", reference).data["exists"])
        self.assertEqual(len(self.call_action(self.alice, "wishlist.list").data["items"]), 1)
        self.assertEqual(self.call_action(self.alice, "wishlist.remove", reference).status_code, 200)
        self.assertFalse(self.call_action(self.alice, "wishlist.check", reference).data["exists"])

    def test_addresses_are_isolated_by_customer(self):
        data = {"recipient_name": "Alice", "phone_number": "12345678", "address_line_1": "Street 1", "city": "Sahiwal", "province": "Punjab"}
        created = self.call_action(self.alice, "addresses.add", data)
        self.assertEqual(created.status_code, 200, created.data)
        address_id = created.data["address"]["id"]
        self.assertEqual(len(self.call_action(self.bob, "addresses.list").data["addresses"]), 0)
        denied = self.call_action(self.bob, "addresses.delete", {"address_id": address_id})
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(len(self.call_action(self.alice, "addresses.list").data["addresses"]), 1)

    def test_read_only_action_families_are_available(self):
        for action, key in (("coupons.list", "coupons"), ("shipments.list", "shipments"), ("returns.list", "returns"), ("tickets.list", "tickets")):
            response = self.call_action(self.alice, action)
            self.assertEqual(response.status_code, 200, (action, response.data))
            self.assertIsInstance(response.data[key], list)

    def test_identity_cannot_be_overridden_in_arguments(self):
        response = self.call_action(self.alice, "wishlist.list", {"verified_customer_id": str(self.bob.pk)})
        self.assertEqual(response.status_code, 400)

    def test_unknown_action_is_not_executable(self):
        response = self.call_action(self.alice, "database.drop", {})
        self.assertEqual(response.status_code, 400)


    def checkout_fixture(self):
        from apps.carts.models import Cart, CartItem
        from apps.orders.models import Address
        from apps.shipping_rates.models import ShippingMethod, ShippingRate, ShippingZone
        from apps.store_settings.models import StoreSettings
        settings = StoreSettings.load()
        settings.allow_cash_on_delivery = True
        settings.allow_bank_transfer = True
        settings.save()
        address = Address.objects.create(user=self.alice, recipient_name="Test Customer", phone_number="03001234567", address_line_1="Test Street 1", city="CheckoutTestCity", province="CheckoutTestProvince", country="Pakistan")
        cart, _ = Cart.objects.get_or_create(user=self.alice)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)
        zone = ShippingZone.objects.create(name="Checkout test zone", code="EPTESTZONE", city=address.city, province=address.province, country=address.country)
        method = ShippingMethod.objects.create(name="Checkout test shipping", code="EPTESTSHIP", is_active=True)
        rate = ShippingRate.objects.create(zone=zone, method=method, charge=Decimal("10.00"), cod_available=True)
        return address, cart, method, rate

    def prepared_checkout(self):
        from apps.engagepilot_integration.services import serialize_cart
        address, cart, method, rate = self.checkout_fixture()
        args = {"address_id": address.pk, "shipping_method_code": method.code, "payment_method": "CASH_ON_DELIVERY"}
        quote = self.call_action(self.alice, "checkout.quote", args)
        self.assertEqual(quote.status_code, 200, quote.data)
        self.assertEqual(Decimal(quote.data["total_amount"]), Decimal("208.00"))
        snapshot = serialize_cart(cart)
        args.update(cart_id=snapshot["cart_id"], expected_lines=[{"line_id": line["line_id"], "quantity": line["quantity"]} for line in snapshot["lines"]], expected_address=quote.data["address_snapshot"], expected_total_amount=quote.data["total_amount"], idempotency_key="test-checkout-" + str(uuid4()))
        return address, cart, method, rate, args

    def test_checkout_quote_then_place_and_idempotent_retry(self):
        from apps.orders.models import Order
        from apps.carts.models import CartItem
        address, cart, method, rate, args = self.prepared_checkout()
        self.assertFalse(Order.objects.filter(customer=self.alice).exists(), "A quote must not create an order")
        shipping = self.call_action(self.alice, "shipping.methods", {"address_id": address.pk})
        self.assertEqual(shipping.status_code, 200, shipping.data)
        self.assertIn(method.code, [item["code"] for item in shipping.data["methods"]])
        first = self.call_action(self.alice, "checkout.place", args)
        self.assertEqual(first.status_code, 200, first.data)
        duplicate = self.call_action(self.alice, "checkout.place", args)
        self.assertEqual(duplicate.status_code, 200, duplicate.data)
        self.assertEqual(first.data["order_number"], duplicate.data["order_number"])
        self.assertEqual(Order.objects.filter(customer=self.alice).count(), 1)
        self.assertFalse(CartItem.objects.filter(cart=cart).exists())
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 4)

    def test_checkout_ownership_and_stale_total_are_rejected(self):
        from apps.orders.models import Order
        address, cart, method, rate, args = self.prepared_checkout()
        other = self.call_action(self.bob, "checkout.quote", {"address_id": address.pk, "shipping_method_code": method.code, "payment_method": "CASH_ON_DELIVERY"})
        self.assertEqual(other.status_code, 404, other.data)
        rate.charge = Decimal("50.00")
        rate.save()
        stale = self.call_action(self.alice, "checkout.place", args)
        self.assertEqual(stale.status_code, 400, stale.data)
        self.assertFalse(Order.objects.filter(customer=self.alice).exists())
        self.assertEqual(cart.items.count(), 1)

    def test_checkout_rejects_changed_address_and_cart(self):
        from apps.orders.models import Order
        address, cart, method, rate, args = self.prepared_checkout()
        address.address_line_1 = "Changed test address"
        address.save()
        changed = self.call_action(self.alice, "checkout.place", args)
        self.assertEqual(changed.status_code, 400, changed.data)
        address.address_line_1 = args["expected_address"]["address_line_1"]
        address.save()
        cart.items.update(quantity=1)
        changed = self.call_action(self.alice, "checkout.place", args)
        self.assertEqual(changed.status_code, 400, changed.data)
        self.assertFalse(Order.objects.filter(customer=self.alice).exists())

    def test_checkout_invalid_payment_or_empty_cart(self):
        address, cart, method, rate = self.checkout_fixture()
        args = {"address_id": address.pk, "shipping_method_code": method.code, "payment_method": "FAKE_PAYMENT"}
        self.assertEqual(self.call_action(self.alice, "checkout.quote", args).status_code, 400)
        cart.items.all().delete()
        args["payment_method"] = "CASH_ON_DELIVERY"
        self.assertEqual(self.call_action(self.alice, "checkout.quote", args).status_code, 400)
