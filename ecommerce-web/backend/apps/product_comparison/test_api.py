from django.test import TestCase
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.products.models import Category, Product
from apps.fashion_profile.models import FashionProfile


class ComparisonAPITests(TestCase):

    base = "/api/product-comparison/"

    def setUp(self):

        cache.clear()

        self.user = get_user_model().objects.create_user(
            username="compare_api_customer",
            email="compareapi@example.com",
            role="CUSTOMER",
        )

        self.api = APIClient()
        self.api.force_authenticate(self.user)

        category = Category.objects.create(
            name="API Comparison Clothing"
        )

        self.ids = []

        for index, fabric in enumerate(
            ["Cotton", "Lawn", "Silk", "Velvet"]
        ):

            product = Product.objects.create(
                category=category,
                name=f"Comparison Product {index}",
                sku=f"API-COMP-{index}",
                price=3000 + index * 1000,
                description="Isolated test product",
                stock=10,
                gender="MEN",
                fabric=fabric,
                fit="REGULAR",
                clothing_type="EASTERN",
            )

            self.ids.append(product.pk)

    def compare(self, **kwargs):

        payload = {
            "product_ids": self.ids[:2],
            **kwargs,
        }

        return self.api.post(
            self.base + "compare/",
            payload,
            format="json",
        )

    def test_guest_rejected(self):

        response = APIClient().get(
            self.base + "config/"
        )

        self.assertIn(response.status_code, [401, 403])

    def test_configuration(self):

        response = self.api.get(
            self.base + "config/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["maximum_products"], 4)

    def test_catalog(self):

        response = self.api.get(
            self.base + "products/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 4)

    def test_search(self):

        response = self.api.get(
            self.base + "products/?search=Product%200"
        )

        self.assertEqual(response.data["count"], 1)

    def test_compare_two(self):

        response = self.compare()

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["product_count"], 2)

    def test_compare_four(self):

        response = self.compare(product_ids=self.ids)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["product_count"], 4)

    def test_minimum_products(self):

        response = self.compare(
            product_ids=self.ids[:1]
        )

        self.assertEqual(response.status_code, 400)

    def test_maximum_products(self):

        response = self.compare(
            product_ids=self.ids + [99999]
        )

        self.assertEqual(response.status_code, 400)

    def test_duplicate_products(self):

        response = self.compare(
            product_ids=[self.ids[0], self.ids[0]]
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_product(self):

        response = self.compare(
            product_ids=[self.ids[0], 999999]
        )

        self.assertEqual(response.status_code, 400)

    def test_budget(self):

        response = self.compare(
            minimum_budget=2000,
            maximum_budget=3500,
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["highlights"]["best_match_id"],
            self.ids[0],
        )

    def test_invalid_budget(self):

        response = self.compare(
            minimum_budget=8000,
            maximum_budget=3000,
        )

        self.assertEqual(response.status_code, 400)

    def test_temperature(self):

        response = self.compare(temperature=40)

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["weather"]["mode"],
            "manual",
        )

    def test_invalid_temperature(self):

        response = self.compare(temperature=200)

        self.assertEqual(response.status_code, 400)

    def test_profile(self):

        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Cotton"],
            personalization_enabled=True,
        )

        response = self.compare(use_profile=True)

        self.assertTrue(response.data["profile_used"])

    def test_profile_disabled(self):

        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Cotton"],
            personalization_enabled=False,
        )

        response = self.compare(use_profile=True)

        self.assertFalse(response.data["profile_used"])

    def test_invalid_measurements(self):

        response = self.compare(
            measurements={"chest": -50}
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_city(self):

        response = self.compare(city="InvalidCity")

        self.assertEqual(response.status_code, 400)

    def test_private_response(self):

        response = self.compare()

        self.assertIn(
            "no-store",
            response["Cache-Control"]
        )

    def test_other_account_rejected(self):

        self.user.role = "ADMIN"
        self.user.save(update_fields=["role"])

        response = self.compare()

        self.assertEqual(response.status_code, 403)
