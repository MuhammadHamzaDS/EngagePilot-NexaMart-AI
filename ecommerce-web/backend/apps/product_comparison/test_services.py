from django.test import TestCase

from apps.products.models import Category, Product

from apps.variants.models import (
    ProductAttribute,
    ProductAttributeValue,
    ProductVariant,
    ProductVariantOption,
)

from .services import (
    validate_product_ids,
    load_comparison_products,
    compare_catalog_products,
)


class LiveComparisonTests(TestCase):

    def setUp(self):

        self.category = Category.objects.create(
            name="Comparison Test Clothing"
        )

        self.first = Product.objects.create(
            name="Test Cotton Kurta",
            category=self.category,
            sku="COMPARE-001",
            description="Test cotton clothing",
            price="3500.00",
            fabric="Cotton",
            gender="MEN",
            clothing_type="EASTERN",
            fit="REGULAR",
            stock=10,
        )

        self.second = Product.objects.create(
            name="Test Lawn Suit",
            category=self.category,
            sku="COMPARE-002",
            description="Test lawn clothing",
            price="6000.00",
            discount_price="5000.00",
            fabric="Lawn",
            gender="WOMEN",
            clothing_type="EASTERN",
            fit="REGULAR",
            stock=5,
        )

        self.ids = [
            self.first.pk,
            self.second.pk,
        ]

    def compare(self):
        return compare_catalog_products(
            product_ids=self.ids
        )

    def test_catalog_loading(self):
        result = self.compare()

        self.assertEqual(result["product_count"], 2)

    def test_order_preserved(self):
        result = load_comparison_products(
            list(reversed(self.ids))
        )

        self.assertEqual(
            result[0]["id"],
            self.second.pk,
        )

    def test_duplicate_product(self):
        with self.assertRaises(ValueError):
            validate_product_ids([1, 1])

    def test_invalid_identifier(self):
        with self.assertRaises(ValueError):
            validate_product_ids([True, 2])

    def test_missing_product(self):
        with self.assertRaises(ValueError):
            load_comparison_products([
                self.first.pk,
                999999,
            ])

    def test_inactive_product(self):

        self.first.is_active = False
        self.first.save()

        with self.assertRaises(ValueError):
            self.compare()

    def test_inactive_category(self):

        self.category.is_active = False
        self.category.save()

        with self.assertRaises(ValueError):
            self.compare()

    def test_lowest_price(self):

        result = self.compare()

        self.assertEqual(
            result["highlights"]["lowest_price_ids"],
            [self.first.pk],
        )

    def test_discount(self):

        result = self.compare()

        self.assertEqual(
            result["highlights"]["highest_discount_ids"],
            [self.second.pk],
        )

    def test_inventory_total(self):

        result = self.compare()

        self.assertEqual(
            result["statistics"]["total_available_units"],
            15,
        )

    def test_no_fake_rating(self):

        result = self.compare()

        self.assertIsNone(
            result["products"][0]["average_rating"]
        )

        self.assertEqual(
            result["highlights"]["highest_rating_ids"],
            [],
        )

    def test_fabric_information(self):

        result = self.compare()

        self.assertEqual(
            result["products"][0]["fabric_information"]["name"],
            "Cotton",
        )

    def test_variant_stock(self):

        ProductVariant.objects.create(
            product=self.first,
            sku="COMPARE-001-M",
            stock=17,
            combination_key="compare-m",
        )

        result = self.compare()

        self.assertEqual(
            result["products"][0]["available_stock"],
            17,
        )

    def test_variant_price(self):

        ProductVariant.objects.create(
            product=self.first,
            sku="COMPARE-001-L",
            stock=10,
            price_override="4200.00",
            combination_key="compare-l",
        )

        result = self.compare()

        self.assertEqual(
            result["products"][0]["final_price"],
            "4200.00",
        )

    def test_size_and_color(self):

        size = ProductAttribute.objects.create(
            name="Size",
            slug="size",
        )

        color = ProductAttribute.objects.create(
            name="Color",
            slug="color",
        )

        medium = ProductAttributeValue.objects.create(
            attribute=size,
            value="M",
        )

        black = ProductAttributeValue.objects.create(
            attribute=color,
            value="Black",
            color_code="#000000",
        )

        variant = ProductVariant.objects.create(
            product=self.first,
            sku="COMPARE-BLACK-M",
            stock=12,
            combination_key="compare-black-m",
        )

        ProductVariantOption.objects.create(
            variant=variant,
            attribute=size,
            value=medium,
        )

        ProductVariantOption.objects.create(
            variant=variant,
            attribute=color,
            value=black,
        )

        result = self.compare()

        product = result["products"][0]

        self.assertEqual(product["available_sizes"], ["M"])
        self.assertEqual(product["available_colors"], ["Black"])

    def test_inactive_variant(self):

        ProductVariant.objects.create(
            product=self.first,
            sku="COMPARE-INACTIVE",
            stock=100,
            is_active=False,
            combination_key="inactive",
        )

        result = self.compare()

        self.assertEqual(
            result["products"][0]["available_stock"],
            0,
        )
