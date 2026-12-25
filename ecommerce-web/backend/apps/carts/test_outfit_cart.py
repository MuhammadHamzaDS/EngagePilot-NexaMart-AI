
from decimal import Decimal

from django.test import TestCase
from django.core.cache import cache

from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.products.models import Product, Category
from apps.variants.models import ProductVariant

from .models import Cart, CartItem


class OutfitCartTests(TestCase):

    def setUp(self):

        cache.clear()

        self.client = APIClient()

        self.user = User.objects.create_user(
            username="outfit_cart_customer",
            email="outfitcart@example.test",
            password="Test_Only_Cart_2026!",
            role=User.Role.CUSTOMER,
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.url = "/api/cart/outfit/"

        self.category = Category.objects.create(
            name="Outfit Test Clothing"
        )

        self.first = self.make_product(
            "Test Kurta",
            "TEST-KURTA",
            "3499.00",
        )

        self.second = self.make_product(
            "Test Shalwar",
            "TEST-SHALWAR",
            "1999.00",
        )

        self.third = self.make_product(
            "Test Shoes",
            "TEST-SHOES",
            "4499.00",
        )

        self.variant = ProductVariant.objects.create(
            product=self.first,
            sku="TEST-KURTA-M",
            combination_key="test-medium",
            stock=5,
        )

    def make_product(self, name, sku, price):

        return Product.objects.create(
            category=self.category,
            name=name,
            sku=sku,
            description="Isolated test product",
            price=Decimal(price),
            stock=10,
            is_active=True,
        )

    def lines(self):

        return [
            {
                "product_id": self.first.pk,
                "variant_id": self.variant.pk,
                "expected_quantity": 0,
                "expected_price": "3499.00",
            },
            {
                "product_id": self.second.pk,
                "expected_quantity": 0,
                "expected_price": "1999.00",
            },
            {
                "product_id": self.third.pk,
                "expected_quantity": 0,
                "expected_price": "4499.00",
            },
        ]

    def submit(self, lines=None):

        return self.client.post(
            self.url,
            {
                "items": (
                    self.lines()
                    if lines is None
                    else lines
                )
            },
            format="json",
        )

    def test_complete_outfit(self):

        response = self.submit()

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertEqual(
            CartItem.objects.count(),
            3,
        )

        self.assertEqual(
            response.data["added_total"],
            "9997.00",
        )

    def test_rollback_on_last_out_of_stock(self):

        self.third.stock = 0
        self.third.save()

        response = self.submit()

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            CartItem.objects.count(),
            0,
        )

    def test_rollback_preserves_existing_items(self):

        cart = Cart.objects.create(
            user=self.user
        )

        original = CartItem.objects.create(
            cart=cart,
            product=self.first,
            variant=self.variant,
            quantity=2,
        )

        self.third.stock = 0
        self.third.save()

        lines = self.lines()
        lines[0]["expected_quantity"] = 2

        response = self.submit(lines)

        self.assertEqual(response.status_code, 400)

        original.refresh_from_db()

        self.assertEqual(original.quantity, 2)
        self.assertEqual(CartItem.objects.count(), 1)

    def test_quantity_merge(self):

        self.submit()

        lines = self.lines()

        for item in lines:
            item["expected_quantity"] = 1

        response = self.submit(lines)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(CartItem.objects.count(), 3)
        self.assertEqual(response.data["cart_count"], 6)

    def test_repeated_request_rejected(self):

        self.submit()

        response = self.submit()

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            Cart.objects.get(user=self.user).total_items,
            3,
        )

    def test_wrong_variant(self):

        lines = self.lines()

        lines[1]["variant_id"] = self.variant.pk

        response = self.submit(lines)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_missing_variant(self):

        lines = self.lines()

        lines[0]["variant_id"] = None

        response = self.submit(lines)

        self.assertEqual(response.status_code, 400)

    def test_inactive_variant(self):

        self.variant.is_active = False
        self.variant.save()

        self.assertEqual(
            self.submit().status_code,
            400,
        )

    def test_inactive_product(self):

        self.second.is_active = False
        self.second.save()

        self.assertEqual(
            self.submit().status_code,
            400,
        )

        self.assertEqual(CartItem.objects.count(), 0)

    def test_stock_not_deducted_on_cart_add(self):

        self.submit()

        self.variant.refresh_from_db()
        self.second.refresh_from_db()

        self.assertEqual(self.variant.stock, 5)
        self.assertEqual(self.second.stock, 10)

    def test_price_change(self):

        lines = self.lines()

        lines[0]["expected_price"] = "1.00"

        response = self.submit(lines)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(CartItem.objects.count(), 0)

    def test_stock_limit_with_existing_quantity(self):

        cart = Cart.objects.create(
            user=self.user
        )

        CartItem.objects.create(
            cart=cart,
            product=self.first,
            variant=self.variant,
            quantity=5,
        )

        lines = self.lines()
        lines[0]["expected_quantity"] = 5

        response = self.submit(lines)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(cart.total_items, 5)

    def test_duplicate_product(self):

        lines = self.lines()

        lines.append(lines[0])

        self.assertEqual(
            self.submit(lines).status_code,
            400,
        )

    def test_empty_outfit(self):

        self.assertEqual(
            self.submit([]).status_code,
            400,
        )

    def test_single_product_rejected(self):

        self.assertEqual(
            self.submit(self.lines()[:1]).status_code,
            400,
        )

    def test_authentication(self):

        self.client.force_authenticate(user=None)

        self.assertIn(
            self.submit().status_code,
            [401, 403],
        )

    def test_admin_rejected(self):

        self.user.role = User.Role.ADMIN
        self.user.save()

        self.assertEqual(
            self.submit().status_code,
            403,
        )

    def test_customer_isolation(self):

        other = User.objects.create_user(
            username="another_cart_customer",
            email="anothercart@example.test",
            password="Test_Only_Cart_2026!",
            role=User.Role.CUSTOMER,
        )

        other_cart, _ = Cart.objects.get_or_create(
            user=other
        )

        self.submit()

        self.assertEqual(other_cart.total_items, 0)

    def test_unrelated_cart_item_preserved(self):

        extra = self.make_product(
            "Existing Item",
            "TEST-EXTRA",
            "500.00",
        )

        cart = Cart.objects.create(user=self.user)

        CartItem.objects.create(
            cart=cart,
            product=extra,
            quantity=2,
        )

        response = self.submit()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(cart.total_items, 5)

    def test_nonexistent_product(self):

        lines = self.lines()
        lines[2]["product_id"] = 999999

        self.assertEqual(
            self.submit(lines).status_code,
            400,
        )

        self.assertEqual(CartItem.objects.count(), 0)
