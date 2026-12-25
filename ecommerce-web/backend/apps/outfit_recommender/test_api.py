
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.core.cache import cache

from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.products.models import Category, Product
from apps.fashion_profile.models import FashionProfile

from .serializers import OutfitRecommendationSerializer


class OutfitAPITests(TestCase):

    def setUp(self):

        cache.clear()

        self.client = APIClient()

        self.user = User.objects.create_user(
            username="outfit_customer",
            email="outfit@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.base = "/api/outfit-recommender/"

        self.category = Category.objects.create(
            name="Men - Eastern Wear",
            slug="men-eastern-wear",
        )

        self.shoes = Category.objects.create(
            name="Shoes & Footwear",
            slug="shoes-footwear",
        )

        self.kurta = self.create_product(
            "Classic Black Kurta",
            "TEST-KURTA",
            "3499.00",
            self.category,
        )

        self.shalwar = self.create_product(
            "White Cotton Shalwar",
            "TEST-SHALWAR",
            "1999.00",
            self.category,
        )

        self.chappal = self.create_product(
            "Brown Peshawari Chappal",
            "TEST-CHAPPAL",
            "4499.00",
            self.shoes,
        )

    def create_product(
        self,
        name,
        sku,
        price,
        category,
    ):

        return Product.objects.create(
            name=name,
            sku=sku,
            price=Decimal(price),
            category=category,
            description="Isolated outfit test.",
            gender="MEN",
            clothing_type="EASTERN",
            fabric="Cotton",
            fit="REGULAR",
            season="ALL_SEASON",
            stock=10,
            is_active=True,
        )

    def recommend(self, **kwargs):

        payload = {
            "product_id": self.kurta.pk,
            "occasion": "eid",
            "temperature": 25,
        }

        payload.update(kwargs)

        return self.client.post(
            self.base + "recommend/",
            payload,
            format="json",
        )

    def test_config(self):

        response = self.client.get(
            self.base + "config/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["currency"],
            "PKR",
        )

    def test_products(self):

        response = self.client.get(
            self.base + "products/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["count"],
            3,
        )

    def test_authentication(self):

        self.client.force_authenticate(
            user=None
        )

        response = self.client.get(
            self.base + "config/"
        )

        self.assertIn(
            response.status_code,
            [401, 403],
        )

    def test_noncustomer_rejected(self):

        self.user.role = User.Role.ADMIN
        self.user.save()

        response = self.client.get(
            self.base + "products/"
        )

        self.assertEqual(
            response.status_code,
            403,
        )

    def test_recommendation(self):

        response = self.recommend(
            maximum_budget=12000
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertEqual(
            response.data["best_look"]["total_price"],
            "9997.00",
        )

    def test_remaining_budget(self):

        response = self.recommend(
            maximum_budget=12000
        )

        self.assertEqual(
            response.data["best_look"]["remaining_budget"],
            "2003.00",
        )

    def test_low_budget(self):

        response = self.recommend(
            maximum_budget=1000
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["total_looks"],
            0,
        )

    def test_invalid_product(self):

        response = self.recommend(
            product_id=999999
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_invalid_variant(self):

        response = self.recommend(
            variant_id=999999
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_negative_budget(self):

        response = self.recommend(
            maximum_budget=-1
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_reversed_budget(self):

        response = self.recommend(
            minimum_budget=10000,
            maximum_budget=5000,
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_invalid_temperature(self):

        response = self.recommend(
            temperature=90
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_invalid_occasion(self):

        response = self.recommend(
            occasion="unknown"
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_invalid_city(self):

        response = self.recommend(
            city="unknown-city"
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_invalid_limit(self):

        response = self.recommend(
            limit=100
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_default_profile_disabled(self):

        response = self.recommend()

        self.assertFalse(
            response.data["profile_used"]
        )

    def test_real_saved_profile(self):

        FashionProfile.objects.create(
            user=self.user,
            personalization_enabled=True,
            maximum_budget=Decimal("12000.00"),
            favorite_fabrics=["Cotton"],
        )

        response = self.recommend(
            use_profile=True
        )

        self.assertEqual(
            response.status_code,
            200,
            response.data,
        )

        self.assertTrue(
            response.data["profile_used"]
        )

        self.assertEqual(
            response.data["maximum_budget"],
            "12000.00",
        )

    def test_other_customer_isolation(self):

        other = User.objects.create_user(
            username="other_outfit_customer",
            email="other-outfit@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        FashionProfile.objects.create(
            user=other,
            personalization_enabled=True,
            maximum_budget=Decimal("1000.00"),
        )

        response = self.recommend(
            use_profile=True,
            user_id=other.pk,
        )

        self.assertFalse(
            response.data["profile_used"]
        )

        self.assertIsNone(
            response.data["maximum_budget"]
        )

    def test_out_of_stock_exclusion(self):

        self.chappal.stock = 0
        self.chappal.save()

        response = self.recommend()

        self.assertEqual(
            response.data["total_looks"],
            0,
        )

    def test_cache_control(self):

        response = self.recommend()

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

    def test_search(self):

        response = self.client.get(
            self.base + "products/",
            {"search": "Kurta"},
        )

        self.assertEqual(
            response.data["count"],
            1,
        )

    def test_manual_weather(self):

        response = self.recommend(
            temperature=35
        )

        self.assertEqual(
            response.data["weather"]["mode"],
            "manual",
        )

    def test_unsupported_collection(self):

        response = self.client.get(
            self.base + "products/",
            {"gender": "INVALID"},
        )

        self.assertEqual(
            response.status_code,
            400,
        )
