
from datetime import timedelta

from django.test import TestCase
from django.core.cache import cache
from django.utils import timezone

from rest_framework.test import APIClient
from rest_framework.exceptions import ValidationError

from apps.accounts.models import User

from .models import (
    WardrobeItem,
    SavedOutfit,
    OutfitPlan,
    WearHistory,
)

from .planner import (
    save_outfit,
    schedule_outfit,
    weekly_calendar,
    mark_outfit_worn,
)


class WeeklyPlannerTests(TestCase):

    def setUp(self):

        cache.clear()

        self.user = User.objects.create_user(
            username="planner_customer",
            email="planner@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.other = User.objects.create_user(
            username="planner_other",
            email="plannerother@example.test",
            password="Test_Only_2026!",
            role=User.Role.CUSTOMER,
        )

        self.client = APIClient()

        self.client.force_authenticate(
            user=self.user
        )

        self.base = "/api/digital-wardrobe/"

        self.today = timezone.localdate()

        self.top = WardrobeItem.objects.create(
            owner=self.user,
            name="Black Kurta",
            category="top",
        )

        self.bottom = WardrobeItem.objects.create(
            owner=self.user,
            name="White Shalwar",
            category="bottom",
        )

        self.foreign = WardrobeItem.objects.create(
            owner=self.other,
            name="Private Shirt",
            category="top",
        )

        self.outfit = save_outfit(
            owner=self.user,
            name="Friday Edit",
            item_ids=[
                self.top.pk,
                self.bottom.pk,
            ],
            occasion="traditional",
        )

    def test_save(self):

        self.assertEqual(
            self.outfit.items.count(),
            2,
        )

    def test_order(self):

        self.assertEqual(
            self.outfit.outfit_items.first().item_id,
            self.top.pk,
        )

    def test_duplicate_rejected(self):

        with self.assertRaises(ValidationError):

            save_outfit(
                owner=self.user,
                name="Duplicate",
                item_ids=[
                    self.top.pk,
                    self.top.pk,
                ],
            )

    def test_single_item_rejected(self):

        with self.assertRaises(ValidationError):

            save_outfit(
                owner=self.user,
                name="Single",
                item_ids=[self.top.pk],
            )

    def test_foreign_item_rejected(self):

        with self.assertRaises(ValidationError):

            save_outfit(
                owner=self.user,
                name="Invalid",
                item_ids=[
                    self.top.pk,
                    self.foreign.pk,
                ],
            )

    def test_archived_item_rejected(self):

        self.top.is_archived = True
        self.top.save()

        with self.assertRaises(ValidationError):

            save_outfit(
                owner=self.user,
                name="Archived",
                item_ids=[
                    self.top.pk,
                    self.bottom.pk,
                ],
            )

    def test_schedule(self):

        plan = schedule_outfit(
            owner=self.user,
            outfit_id=self.outfit.pk,
            date=self.today,
        )

        self.assertEqual(
            plan.owner_id,
            self.user.pk,
        )

    def test_future_schedule(self):

        tomorrow = self.today + timedelta(days=1)

        plan = schedule_outfit(
            owner=self.user,
            outfit_id=self.outfit.pk,
            date=tomorrow,
        )

        self.assertEqual(plan.date, tomorrow)

    def test_past_schedule_rejected(self):

        with self.assertRaises(ValidationError):

            schedule_outfit(
                owner=self.user,
                outfit_id=self.outfit.pk,
                date=self.today - timedelta(days=1),
            )

    def test_duplicate_plan(self):

        schedule_outfit(
            owner=self.user,
            outfit_id=self.outfit.pk,
            date=self.today,
        )

        with self.assertRaises(ValidationError):

            schedule_outfit(
                owner=self.user,
                outfit_id=self.outfit.pk,
                date=self.today,
            )

    def test_foreign_plan(self):

        with self.assertRaises(ValidationError):

            schedule_outfit(
                owner=self.other,
                outfit_id=self.outfit.pk,
                date=self.today,
            )

    def test_seven_days(self):

        result = weekly_calendar(
            owner=self.user
        )

        self.assertEqual(
            len(result["days"]),
            7,
        )

    def test_week_boundaries(self):

        from datetime import date

        result = weekly_calendar(
            owner=self.user
        )

        self.assertEqual(
            date.fromisoformat(
                result["week_start"]
            ).weekday(),
            0,
        )

        self.assertEqual(
            date.fromisoformat(
                result["week_end"]
            ).weekday(),
            6,
        )

    def test_plan_count(self):

        schedule_outfit(
            owner=self.user,
            outfit_id=self.outfit.pk,
            date=self.today,
        )

        result = weekly_calendar(
            owner=self.user
        )

        self.assertEqual(result["total_plans"], 1)
        self.assertEqual(result["planned_days"], 1)

    def test_calendar_isolation(self):

        schedule_outfit(
            owner=self.user,
            outfit_id=self.outfit.pk,
            date=self.today,
        )

        result = weekly_calendar(
            owner=self.other
        )

        self.assertEqual(result["total_plans"], 0)

    def test_worn(self):

        result = mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
        )

        self.assertEqual(
            result["records_created"],
            2,
        )

    def test_laundry_update(self):

        mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
        )

        self.top.refresh_from_db()

        self.assertEqual(
            self.top.laundry_status,
            "WORN",
        )

    def test_optional_laundry(self):

        mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
            mark_laundry=False,
        )

        self.top.refresh_from_db()

        self.assertEqual(
            self.top.laundry_status,
            "CLEAN",
        )

    def test_repeated_worn(self):

        mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
        )

        result = mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
        )

        self.assertEqual(
            result["records_created"],
            0,
        )

        self.assertEqual(
            WearHistory.objects.count(),
            2,
        )

    def test_foreign_worn_rejected(self):

        with self.assertRaises(ValidationError):

            mark_outfit_worn(
                owner=self.other,
                outfit_id=self.outfit.pk,
            )

    def test_future_worn_rejected(self):

        with self.assertRaises(ValidationError):

            mark_outfit_worn(
                owner=self.user,
                outfit_id=self.outfit.pk,
                worn_on=self.today + timedelta(days=1),
            )

    def test_historical_wear_preserves_laundry(self):

        mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
            worn_on=self.today - timedelta(days=1),
        )

        self.top.refresh_from_db()

        self.assertEqual(
            self.top.laundry_status,
            "CLEAN",
        )

    def test_washing_rollback(self):

        self.bottom.laundry_status = "WASHING"
        self.bottom.save()

        with self.assertRaises(ValidationError):

            mark_outfit_worn(
                owner=self.user,
                outfit_id=self.outfit.pk,
            )

        self.top.refresh_from_db()

        self.assertEqual(
            self.top.laundry_status,
            "CLEAN",
        )

        self.assertEqual(
            WearHistory.objects.count(),
            0,
        )

    def test_api_list(self):

        response = self.client.get(
            self.base + "outfits/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)

    def test_api_create(self):

        response = self.client.post(
            self.base + "outfits/",
            {
                "name": "My Eid Outfit",
                "item_ids": [
                    self.top.pk,
                    self.bottom.pk,
                ],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
            response.data,
        )

    def test_api_favorite(self):

        response = self.client.patch(
            self.base + f"outfits/{self.outfit.pk}/",
            {"is_favorite": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.outfit.refresh_from_db()

        self.assertTrue(self.outfit.is_favorite)

    def test_api_calendar(self):

        response = self.client.get(
            self.base + "planner/"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            len(response.data["days"]),
            7,
        )

    def test_api_invalid_date(self):

        response = self.client.get(
            self.base + "planner/",
            {"date": "invalid-date"},
        )

        self.assertEqual(response.status_code, 400)

    def test_api_mark_worn(self):

        response = self.client.post(
            self.base + f"outfits/{self.outfit.pk}/worn/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, 200)

    def test_api_history(self):

        mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
        )

        response = self.client.get(
            self.base + "history/"
        )

        self.assertEqual(response.data["count"], 2)

    def test_guest(self):

        self.client.force_authenticate(user=None)

        response = self.client.get(
            self.base + "planner/"
        )

        self.assertIn(response.status_code, [401, 403])

    def test_foreign_outfit_access(self):

        self.client.force_authenticate(
            user=self.other
        )

        response = self.client.get(
            self.base + f"outfits/{self.outfit.pk}/"
        )

        self.assertEqual(response.status_code, 404)

    def test_delete_outfit(self):

        response = self.client.delete(
            self.base + f"outfits/{self.outfit.pk}/"
        )

        self.assertEqual(response.status_code, 204)

        self.assertEqual(
            WardrobeItem.objects.filter(
                owner=self.user
            ).count(),
            2,
        )

    def test_delete_preserves_history(self):

        mark_outfit_worn(
            owner=self.user,
            outfit_id=self.outfit.pk,
        )

        self.outfit.delete()

        self.assertEqual(
            WearHistory.objects.count(),
            2,
        )

    def test_no_store(self):

        response = self.client.get(
            self.base + "planner/"
        )

        self.assertIn(
            "no-store",
            response["Cache-Control"],
        )
