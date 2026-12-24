from django.test import TestCase
from django.contrib.auth import get_user_model

from apps.products.models import Category, Product
from apps.variants.models import ProductVariant
from apps.fashion_profile.models import FashionProfile

from .services import (
    personalized_fabric_recommendations,
    customer_preferences,
    normalize_budget,
)


class FabricMatchingTests(TestCase):

    def setUp(self):

        self.user = get_user_model().objects.create_user(
            username="fabric_customer",
            email="fabric@example.com",
            role="CUSTOMER",
        )

        self.category = Category.objects.create(
            name="Fabric Test Collection"
        )

        self.product = Product.objects.create(
            name="Test Cotton Kurta",
            sku="FABRIC-TEST-001",
            category=self.category,
            description="Test clothing",
            gender="MEN",
            clothing_type="EASTERN",
            fabric="Cotton",
            fit="REGULAR",
            price="3500.00",
            stock=10,
        )

    def recommend(self, **kwargs):
        return personalized_fabric_recommendations(
            user=self.user,
            **kwargs,
        )

    def test_matching_product(self):
        result = self.recommend(fabric="Cotton")
        self.assertEqual(len(result["products"]), 1)

    def test_collection_filter(self):
        result = self.recommend(collection="WOMEN")
        self.assertEqual(len(result["products"]), 0)

    def test_budget_filter(self):
        result = self.recommend(maximum_budget=2000)
        self.assertEqual(len(result["products"]), 0)

    def test_valid_budget(self):
        result = self.recommend(
            minimum_budget=3000,
            maximum_budget=4000,
        )
        self.assertEqual(len(result["products"]), 1)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            normalize_budget(-100)

    def test_out_of_stock(self):
        self.product.stock = 0
        self.product.save()

        result = self.recommend(fabric="Cotton")
        self.assertEqual(len(result["products"]), 0)

    def test_inactive_product(self):
        self.product.is_active = False
        self.product.save()

        result = self.recommend(fabric="Cotton")
        self.assertEqual(len(result["products"]), 0)

    def test_variant_inventory(self):
        ProductVariant.objects.create(
            product=self.product,
            sku="FABRIC-TEST-M",
            combination_key="fabric-test-m",
            stock=7,
        )

        result = self.recommend(fabric="Cotton")

        self.assertEqual(
            result["products"][0]["available_stock"],
            7,
        )

    def test_variant_price_override(self):
        ProductVariant.objects.create(
            product=self.product,
            sku="FABRIC-TEST-L",
            combination_key="fabric-test-l",
            price_override="6000.00",
            stock=5,
        )

        result = self.recommend(
            fabric="Cotton",
            maximum_budget=4000,
        )

        self.assertEqual(len(result["products"]), 0)

    def test_profile_enabled(self):
        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Cotton"],
            personalization_enabled=True,
        )

        result = self.recommend(use_profile=True)
        self.assertTrue(result["profile_used"])

    def test_profile_disabled(self):
        FashionProfile.objects.create(
            user=self.user,
            favorite_fabrics=["Cotton"],
            personalization_enabled=False,
        )

        self.assertEqual(
            customer_preferences(self.user),
            {},
        )

    def test_manual_budget_override(self):
        FashionProfile.objects.create(
            user=self.user,
            maximum_budget=2000,
            personalization_enabled=True,
        )

        result = self.recommend(
            use_profile=True,
            maximum_budget=5000,
        )

        self.assertEqual(len(result["products"]), 1)

    def test_unknown_fabric(self):
        with self.assertRaises(ValueError):
            self.recommend(fabric="Unknown Fabric")

    def test_inactive_category(self):
        self.category.is_active = False
        self.category.save()

        result = self.recommend(fabric="Cotton")
        self.assertEqual(len(result["products"]), 0)

    def test_clothing_type(self):
        result = self.recommend(
            clothing_type="WESTERN"
        )
        self.assertEqual(len(result["products"]), 0)
