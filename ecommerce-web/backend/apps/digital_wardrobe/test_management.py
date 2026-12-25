
from django.test import TestCase
from django.core.cache import cache

from rest_framework.test import APIClient

from apps.accounts.models import User

from .models import WardrobeItem


class WardrobeManagementTests(TestCase):

    def setUp(self):

        cache.clear()

        self.client = APIClient()

        self.user = User.objects.create_user(
            username="wardrobe_api_user",
            email="wardrobeapi@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.other = User.objects.create_user(
            username="wardrobe_api_other",
            email="wardrobeapiother@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.base = "/api/digital-wardrobe/items/"

        self.item = WardrobeItem.objects.create(
            owner=self.user,
            name="Black Kurta",
            category="top",
            color_name="Black",
            color_hex="#000000",
            brand="NexaMart",
            fabric="Cotton",
            purchase_price="3499.00",
        )

        self.foreign = WardrobeItem.objects.create(
            owner=self.other,
            name="Private Shirt",
            category="top",
            purchase_price="9999.00",
        )

        self.url = f"{self.base}{self.item.pk}/"

        self.foreign_url = (
            f"{self.base}{self.foreign.pk}/"
        )

    def test_create(self):

        response = self.client.post(
            self.base,
            {
                "name": "Blue Shirt",
                "category": "top",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

    def test_owner_injection_blocked(self):

        response = self.client.post(
            self.base,
            {
                "owner": self.other.pk,
                "name": "Blue Shirt",
                "category": "top",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)

        created = WardrobeItem.objects.get(
            pk=response.data["id"]
        )

        self.assertEqual(created.owner, self.user)

    def test_list_isolation(self):

        response = self.client.get(self.base)

        self.assertEqual(
            response.data["count"],
            1,
        )

    def test_detail(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_cross_customer_detail(self):

        response = self.client.get(self.foreign_url)

        self.assertEqual(response.status_code, 404)

    def test_cross_customer_edit(self):

        response = self.client.patch(
            self.foreign_url,
            {"name": "Changed"},
            format="json",
        )

        self.assertEqual(response.status_code, 404)

    def test_cross_customer_delete(self):

        response = self.client.delete(self.foreign_url)

        self.assertEqual(response.status_code, 404)

    def test_edit(self):

        response = self.client.patch(
            self.url,
            {"name": "Premium Kurta"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.item.refresh_from_db()

        self.assertEqual(
            self.item.name,
            "Premium Kurta",
        )

    def test_delete(self):

        response = self.client.delete(self.url)

        self.assertEqual(response.status_code, 204)

    def test_favorite(self):

        response = self.client.post(
            self.url + "favorite/",
            {"is_favorite": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.item.refresh_from_db()

        self.assertTrue(self.item.is_favorite)

    def test_archive(self):

        response = self.client.post(
            self.url + "archive/",
            {"is_archived": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        result = self.client.get(self.base)

        self.assertEqual(result.data["count"], 0)

    def test_restore(self):

        self.item.is_archived = True
        self.item.save()

        response = self.client.post(
            self.url + "archive/",
            {"is_archived": False},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.item.refresh_from_db()
        self.assertFalse(self.item.is_archived)

    def test_archived_filter(self):

        self.item.is_archived = True
        self.item.save()

        response = self.client.get(
            self.base,
            {"archived": "true"},
        )

        self.assertEqual(response.data["count"], 1)

    def test_laundry(self):

        response = self.client.post(
            self.url + "laundry/",
            {"laundry_status": "WASHING"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.item.refresh_from_db()

        self.assertFalse(
            self.item.available_for_outfit
        )

    def test_invalid_laundry(self):

        response = self.client.post(
            self.url + "laundry/",
            {"laundry_status": "INVALID"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_favorite_filter(self):

        response = self.client.get(
            self.base,
            {"favorite": "true"},
        )

        self.assertEqual(response.data["count"], 0)

    def test_search(self):

        response = self.client.get(
            self.base,
            {"search": "kurta"},
        )

        self.assertEqual(response.data["count"], 1)

    def test_brand_search(self):

        response = self.client.get(
            self.base,
            {"search": "nexamart"},
        )

        self.assertEqual(response.data["count"], 1)

    def test_fabric_filter(self):

        response = self.client.get(
            self.base,
            {"fabric": "cotton"},
        )

        self.assertEqual(response.data["count"], 1)

    def test_category_filter(self):

        response = self.client.get(
            self.base,
            {"category": "footwear"},
        )

        self.assertEqual(response.data["count"], 0)

    def test_invalid_category(self):

        response = self.client.get(
            self.base,
            {"category": "electronics"},
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_price(self):

        response = self.client.patch(
            self.url,
            {"purchase_price": "-100.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_manual_color(self):

        response = self.client.patch(
            self.url,
            {
                "color_name": "White",
                "color_hex": "#FFFFFF",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.item.refresh_from_db()

        self.assertEqual(
            self.item.color_source,
            "MANUAL",
        )

    def test_invalid_hex(self):

        response = self.client.patch(
            self.url,
            {"color_hex": "invalid"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)

    def test_private_image_path(self):

        response = self.client.get(self.url)

        self.assertNotIn("image", response.data)
        self.assertNotIn("owner", response.data)

    def test_statistics(self):

        response = self.client.get(
            self.base + "statistics/"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.data["total_items"],
            1,
        )

    def test_statistics_customer_isolation(self):

        from decimal import Decimal

        response = self.client.get(
            self.base + "statistics/"
        )

        self.assertEqual(
            Decimal(response.data["total_value"]),
            Decimal("3499.00"),
        )

    def test_config(self):

        response = self.client.get(
            self.base + "config/"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(response.data["categories"]),
            9,
        )

    def test_guest(self):

        self.client.force_authenticate(user=None)

        response = self.client.get(self.base)

        self.assertIn(
            response.status_code,
            [401, 403],
        )

    def test_admin_blocked(self):

        self.user.role = User.Role.ADMIN
        self.user.save()

        response = self.client.get(self.base)

        self.assertEqual(response.status_code, 403)

    def test_cache_control(self):

        response = self.client.get(self.base)

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )

    def test_invalid_ordering(self):

        response = self.client.get(
            self.base,
            {"ordering": "owner"},
        )

        self.assertEqual(response.status_code, 400)

    def test_available_filter(self):

        self.item.laundry_status = "WASHING"
        self.item.save()

        response = self.client.get(
            self.base,
            {"available": "true"},
        )

        self.assertEqual(response.data["count"], 0)
