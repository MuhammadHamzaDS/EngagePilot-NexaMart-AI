from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import FashionProfile


class FashionProfileTests(TestCase):

    url = "/api/fashion-profile/me/"

    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="fashion_test_1",
            email="fashion1@example.com",
            role="CUSTOMER",
        )

        self.other = User.objects.create_user(
            username="fashion_test_2",
            email="fashion2@example.com",
            role="CUSTOMER",
        )

        self.api = APIClient()
        self.api.force_authenticate(self.user)

    def test_authentication_required(self):
        response = APIClient().get(self.url)
        self.assertIn(response.status_code, [401, 403])

    def test_empty_profile(self):
        response = self.api.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["exists"])
        self.assertEqual(FashionProfile.objects.count(), 0)

    def test_create_and_update(self):
        response = self.api.post(self.url, {
            "preferred_size": "M",
            "preferred_fit": "REGULAR",
            "favorite_colors": ["Black", "White"],
            "height_cm": "180",
        }, format="json")

        self.assertEqual(response.status_code, 201, response.data)

        response = self.api.patch(self.url, {
            "preferred_size": "L",
        }, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["profile"]["preferred_size"], "L")

    def test_budget_validation(self):
        response = self.api.patch(self.url, {
            "minimum_budget": 10000,
            "maximum_budget": 5000,
        }, format="json")

        self.assertEqual(response.status_code, 400)

    def test_customer_isolation(self):
        self.api.patch(self.url, {
            "preferred_size": "XL",
            "user": self.other.pk,
        }, format="json")

        self.assertTrue(
            FashionProfile.objects.filter(user=self.user).exists()
        )

        self.api.force_authenticate(self.other)
        response = self.api.get(self.url)
        self.assertFalse(response.data["exists"])

    def test_color_consent(self):
        response = self.api.patch(self.url, {
            "seasonal_palette": "True Autumn",
            "recommended_colors": ["Olive"],
        }, format="json")

        self.assertEqual(response.status_code, 400)

    def test_revoke_color_consent(self):
        response = self.api.patch(self.url, {
            "color_profile_consent": True,
            "seasonal_palette": "True Autumn",
            "recommended_colors": ["Olive"],
        }, format="json")

        self.assertEqual(response.status_code, 201, response.data)

        response = self.api.patch(self.url, {
            "color_profile_consent": False,
        }, format="json")

        self.assertEqual(response.data["profile"]["seasonal_palette"], "")
        self.assertEqual(response.data["profile"]["recommended_colors"], [])

    def test_delete(self):
        self.api.patch(self.url, {
            "preferred_size": "M",
        }, format="json")

        response = self.api.delete(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FashionProfile.objects.exists())
