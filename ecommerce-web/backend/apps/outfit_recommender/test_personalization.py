
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace

from .personalization import (
    normalize,
    normalize_list,
    load_preferences,
    personalize_candidate,
    personalize_groups,
    resolve_budget,
    resolve_occasion,
)


def sample():

    return {
        "id": 1,
        "price": "1999.00",
        "role": "bottom",
        "recommended_color": "White",
        "fabric": "Cotton",
        "fit": "REGULAR",
        "clothing_type": "EASTERN",
        "intelligence_score": 80,
        "reasons": [],
        "considerations": [],
        "matching_options": [
            {
                "size": "M",
                "stock": 10,
                "color_code": "#FFFFFF",
            },
        ],
    }


class PersonalizationTests(TestCase):

    def test_normalize(self):
        self.assertEqual(
            normalize(" NAVY_BLUE "),
            "navy blue",
        )

    def test_color_objects(self):
        self.assertEqual(
            normalize_list([{"name": "Black"}]),
            {"black"},
        )

    def test_disabled(self):
        self.assertEqual(
            load_preferences(None, False),
            {},
        )

    def test_authentication_required(self):
        with self.assertRaises(PermissionError):
            load_preferences(None, True)

    def test_customer_only(self):

        user = SimpleNamespace(
            is_authenticated=True,
            role="ADMIN",
        )

        with self.assertRaises(PermissionError):
            load_preferences(user, True)

    def test_saved_budget(self):

        result = resolve_budget({
            "minimum_budget": 1000,
            "maximum_budget": 12000,
        })

        self.assertEqual(result, (1000, 12000))

    def test_manual_budget_priority(self):

        result = resolve_budget(
            {"maximum_budget": 5000},
            maximum_budget=12000,
        )

        self.assertEqual(result, (None, 12000))

    def test_occasion(self):

        result = resolve_occasion(
            {"preferred_occasions": {"eid"}},
            None,
            {"eid": ()},
        )

        self.assertEqual(result, "eid")

    def test_manual_occasion(self):

        result = resolve_occasion(
            {"preferred_occasions": {"eid"}},
            "office",
            {"eid": (), "office": ()},
        )

        self.assertEqual(result, "office")

    def test_favorite_color(self):

        result = personalize_candidate(
            sample(),
            {"favorite_colors": {"white"}},
        )

        self.assertEqual(
            result["personalization_score"],
            100,
        )

    def test_fabric(self):

        result = personalize_candidate(
            sample(),
            {"favorite_fabrics": {"cotton"}},
        )

        self.assertEqual(
            result["personalization_score"],
            100,
        )

    def test_size_available(self):

        result = personalize_candidate(
            sample(),
            {"preferred_size": "m"},
        )

        self.assertTrue(
            result["preferred_size_available"]
        )

    def test_size_unavailable(self):

        result = personalize_candidate(
            sample(),
            {"preferred_size": "xl"},
        )

        self.assertFalse(
            result["preferred_size_available"]
        )

    def test_footwear_size_not_inferred(self):

        item = sample()
        item["role"] = "footwear"

        result = personalize_candidate(
            item,
            {"preferred_size": "m"},
        )

        self.assertIsNone(
            result["preferred_size_available"]
        )

    def test_no_consent(self):

        result = personalize_candidate(
            sample(),
            {
                "color_consent": False,
                "recommended_colors": {"white"},
            },
        )

        self.assertIsNone(
            result["personalization_score"]
        )

    def test_palette_consent(self):

        result = personalize_candidate(
            sample(),
            {
                "color_consent": True,
                "recommended_colors": {"white"},
            },
        )

        self.assertEqual(
            result["personalization_score"],
            100,
        )

    def test_profile_disabled_preserves_score(self):

        result = personalize_candidate(
            sample(),
            {},
        )

        self.assertEqual(
            result["intelligence_score"],
            80,
        )

    def test_preferred_fit(self):

        result = personalize_candidate(
            sample(),
            {"preferred_fit": "regular"},
        )

        self.assertEqual(
            result["personalization_score"],
            100,
        )

    def test_clothing_type(self):

        result = personalize_candidate(
            sample(),
            {"preferred_clothing": "eastern"},
        )

        self.assertEqual(
            result["personalization_score"],
            100,
        )

    def test_ranking(self):

        first = sample()
        second = sample()

        second["id"] = 2
        second["recommended_color"] = "Black"

        result = personalize_groups(
            {"bottom": [first, second]},
            {"favorite_colors": {"black"}},
        )

        self.assertEqual(
            result["bottom"][0]["id"],
            2,
        )

    def test_profile_lookup_is_scoped(self):

        user = SimpleNamespace(
            is_authenticated=True,
            role="CUSTOMER",
        )

        with patch(
            "apps.fashion_profile.models.FashionProfile.objects.filter"
        ) as query:

            query.return_value.first.return_value = None

            result = load_preferences(user, True)

            query.assert_called_once_with(
                user=user,
                personalization_enabled=True,
            )

            self.assertEqual(result, {})
