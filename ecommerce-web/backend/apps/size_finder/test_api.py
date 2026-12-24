from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.products.models import Product, Category
from apps.variants.models import (
    ProductAttribute,
    ProductAttributeValue,
    ProductVariant,
    ProductVariantOption,
)

from apps.fashion_profile.models import FashionProfile
from .models import ProductSizeChart


class SizeFinderAPITests(TestCase):

    url = "/api/size-finder/recommend/"

    def setUp(self):

        self.user = get_user_model().objects.create_user(
            username="size_test_customer",
            email="size@example.com",
            role="CUSTOMER",
        )

        self.api = APIClient()
        self.api.force_authenticate(self.user)

        category = Category.objects.create(
            name="Test Clothing"
        )

        self.product = Product.objects.create(
            name="Test Kurta",
            category=category,
            price="3500.00",
            sku="SIZE-TEST-001",
            description="Test garment",
            gender="MEN",
            clothing_type="EASTERN",
            fit="REGULAR",
        )

        attribute = ProductAttribute.objects.create(
            name="Size",
            slug="size",
        )

        size = ProductAttributeValue.objects.create(
            attribute=attribute,
            value="M",
            slug="m",
        )

        self.variant = ProductVariant.objects.create(
            product=self.product,
            sku="SIZE-TEST-M",
            stock=15,
            combination_key="test-size-m",
        )

        ProductVariantOption.objects.create(
            variant=self.variant,
            attribute=attribute,
            value=size,
        )

        self.chart = ProductSizeChart.objects.create(
            product=self.product,
            size=size,
            chest_min_cm=94,
            chest_max_cm=102,
            waist_min_cm=76,
            waist_max_cm=90,
            source="Isolated test fixture",
            is_verified=True,
        )

        self.payload = {
            "product_slug": self.product.slug,
            "measurements": {
                "chest": 98,
                "waist": 82,
            },
        }

    def test_login_required(self):

        result = APIClient().post(
            self.url,
            self.payload,
            format="json",
        )

        self.assertIn(result.status_code, [401, 403])

    def test_recommendation(self):

        result = self.api.post(
            self.url,
            self.payload,
            format="json",
        )

        self.assertEqual(result.status_code, 200, result.data)

        self.assertEqual(
            result.data["recommendation"]["recommended_size"],
            "M",
        )

    def test_live_stock(self):

        result = self.api.post(
            self.url,
            self.payload,
            format="json",
        )

        self.assertEqual(
            result.data["recommended_inventory"]["stock"],
            15,
        )

    def test_out_of_stock(self):

        self.variant.stock = 0
        self.variant.save()

        result = self.api.post(
            self.url,
            self.payload,
            format="json",
        )

        self.assertEqual(
            result.data["availability"],
            "out_of_stock",
        )

    def test_missing_measurements(self):

        result = self.api.post(
            self.url,
            {"product_slug": self.product.slug},
            format="json",
        )

        self.assertEqual(
            result.data["recommendation"]["status"],
            "missing_measurements",
        )

    def test_profile_integration(self):

        FashionProfile.objects.create(
            user=self.user,
            chest_cm=98,
            waist_cm=82,
            personalization_enabled=True,
        )

        result = self.api.post(
            self.url,
            {
                "product_slug": self.product.slug,
                "use_profile": True,
            },
            format="json",
        )

        self.assertEqual(
            result.data["measurement_source"],
            "fashion_profile",
        )

        self.assertEqual(
            result.data["recommendation"]["recommended_size"],
            "M",
        )

    def test_disabled_personalization(self):

        FashionProfile.objects.create(
            user=self.user,
            chest_cm=98,
            waist_cm=82,
            personalization_enabled=False,
        )

        result = self.api.post(
            self.url,
            {
                "product_slug": self.product.slug,
                "use_profile": True,
            },
            format="json",
        )

        self.assertEqual(
            result.data["measurement_source"],
            "none",
        )

    def test_unverified_chart(self):

        self.chart.is_verified = False
        self.chart.save()

        result = self.api.post(
            self.url,
            self.payload,
            format="json",
        )

        self.assertEqual(
            result.data["recommendation"]["status"],
            "chart_unavailable",
        )

    def test_product_listing(self):

        result = self.api.get(
            "/api/size-finder/products/"
        )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["count"], 1)

    def test_product_chart(self):

        result = self.api.get(
            f"/api/size-finder/chart/{self.product.slug}/"
        )

        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.data["chart_available"])

    def test_invalid_measurements(self):

        result = self.api.post(
            self.url,
            {
                "product_slug": self.product.slug,
                "measurements": {"chest": -100},
            },
            format="json",
        )

        self.assertEqual(result.status_code, 400)

    def test_manual_override(self):

        FashionProfile.objects.create(
            user=self.user,
            chest_cm=120,
            waist_cm=82,
            personalization_enabled=True,
        )

        result = self.api.post(
            self.url,
            {
                "product_slug": self.product.slug,
                "use_profile": True,
                "measurements": {"chest": 98},
            },
            format="json",
        )

        self.assertEqual(
            result.data["recommendation"]["recommended_size"],
            "M",
        )
