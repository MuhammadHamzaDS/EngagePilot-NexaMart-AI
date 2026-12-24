from django.test import SimpleTestCase

from .engine import (
    compare_products,
    score_product,
    price_information,
    money,
    WEIGHTS,
)


class ComparisonEngineTests(SimpleTestCase):

    def setUp(self):

        self.first = {
            "id": 19,
            "name": "Classic Black Kurta",
            "price": "3499.00",
            "final_price": "3499.00",
            "available_stock": 75,
            "fabric": "Cotton",
            "fit": "REGULAR",
            "clothing_type": "EASTERN",
            "available_colors": ["Black"],
            "size_status": "recommended",
            "matching_size_in_stock": True,
        }

        self.second = {
            "id": 20,
            "name": "Premium Shalwar Kameez",
            "price": "4999.00",
            "final_price": "4999.00",
            "available_stock": 50,
            "fabric": "Cotton",
            "fit": "REGULAR",
            "clothing_type": "EASTERN",
            "available_colors": ["White"],
            "size_status": "recommended",
            "matching_size_in_stock": True,
        }

        self.preferences = {
            "minimum_budget": 2000,
            "maximum_budget": 4000,
            "favorite_fabrics": ["Cotton"],
            "favorite_colors": ["Black"],
            "preferred_fit": "REGULAR",
            "preferred_clothing": "EASTERN",
        }

    def test_weights(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)

    def test_best_match(self):

        result = compare_products(
            products=[self.first, self.second],
            preferences=self.preferences,
            temperature=40,
        )

        self.assertEqual(
            result["highlights"]["best_match_id"],
            19,
        )

    def test_full_match(self):

        result = score_product(
            product=self.first,
            preferences=self.preferences,
            temperature=40,
        )

        self.assertEqual(result["match_score"], 100)

    def test_minimum_products(self):
        with self.assertRaises(ValueError):
            compare_products(products=[self.first])

    def test_maximum_products(self):
        with self.assertRaises(ValueError):
            compare_products(
                products=[
                    {**self.first, "id": i}
                    for i in range(5)
                ]
            )

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            compare_products(
                products=[self.first, self.first]
            )

    def test_lowest_price(self):
        result = compare_products(
            products=[self.first, self.second],
        )
        self.assertEqual(
            result["highlights"]["lowest_price_ids"],
            [19],
        )

    def test_discount(self):
        result = price_information({
            "price": 5000,
            "final_price": 4000,
        })
        self.assertEqual(
            result["discount_percentage"],
            20,
        )

    def test_no_discount(self):
        result = price_information(self.first)
        self.assertEqual(result["discount_percentage"], 0)

    def test_out_of_stock(self):
        self.first["available_stock"] = 0

        result = compare_products(
            products=[self.first, self.second],
            preferences=self.preferences,
        )

        self.assertEqual(
            result["highlights"]["best_match_id"],
            20,
        )

    def test_no_information(self):
        result = score_product(
            product={
                "price": 1000,
                "available_stock": 1,
            }
        )
        self.assertIsNone(result["match_score"])

    def test_invalid_price(self):
        with self.assertRaises(ValueError):
            money(-1)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            score_product(
                product=self.first,
                preferences={
                    "minimum_budget": 5000,
                    "maximum_budget": 1000,
                },
            )

    def test_size_unavailable(self):

        self.first["matching_size_in_stock"] = False

        result = score_product(
            product=self.first,
            preferences=self.preferences,
        )

        self.assertFalse(result["eligible"])

    def test_demo_size_excluded(self):

        self.first["demo_size_chart"] = True

        result = score_product(
            product=self.first,
            preferences=self.preferences,
        )

        self.assertNotIn(
            "size",
            result["breakdown"]
        )

    def test_all_out_of_stock(self):

        self.first["available_stock"] = 0
        self.second["available_stock"] = 0

        result = compare_products(
            products=[self.first, self.second],
            preferences=self.preferences,
        )

        self.assertIsNone(
            result["highlights"]["best_match_id"]
        )
