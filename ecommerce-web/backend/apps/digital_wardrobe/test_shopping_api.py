
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import resolve

from rest_framework.test import (
    APIRequestFactory,
    force_authenticate,
)

from .shopping_views import (
    ShoppingSerializer,
    ShoppingConfigView,
    ShoppingRecommendationView,
    ShoppingThrottle,
)

from .shopping import recommend_shopping


class ShoppingValidationTests(SimpleTestCase):

    def valid(self,data):
        return ShoppingSerializer(data=data).is_valid()

    def test_empty(self):
        self.assertTrue(self.valid({}))

    def test_budget(self):
        self.assertTrue(self.valid({"budget":"5000.00"}))

    def test_negative_budget(self):
        self.assertFalse(self.valid({"budget":-50}))

    def test_zero_budget(self):
        self.assertFalse(self.valid({"budget":0}))

    def test_invalid_budget(self):
        self.assertFalse(self.valid({"budget":"abc"}))

    def test_men(self):
        self.assertTrue(self.valid({"gender":"MEN"}))

    def test_women(self):
        self.assertTrue(self.valid({"gender":"WOMEN"}))

    def test_kids(self):
        self.assertTrue(self.valid({"gender":"KIDS"}))

    def test_unisex(self):
        self.assertTrue(self.valid({"gender":"UNISEX"}))

    def test_invalid_gender(self):
        self.assertFalse(self.valid({"gender":"INVALID"}))

    def test_category(self):
        self.assertTrue(self.valid({"category":"footwear"}))

    def test_invalid_category(self):
        self.assertFalse(self.valid({"category":"electronics"}))

    def test_size(self):
        self.assertTrue(self.valid({
            "size":"M",
            "category":"top",
        }))

    def test_size_without_category(self):
        self.assertFalse(self.valid({"size":"M"}))

    def test_long_size(self):
        self.assertFalse(self.valid({
            "size":"X"*50,
            "category":"top",
        }))

    def test_sahiwal(self):
        self.assertTrue(self.valid({"city":"Sahiwal"}))

    def test_city_normalization(self):
        serializer = ShoppingSerializer(
            data={"city":"sahiwal"}
        )
        self.assertTrue(serializer.is_valid())
        self.assertEqual(
            serializer.validated_data["city"],
            "Sahiwal",
        )

    def test_invalid_city(self):
        self.assertFalse(self.valid({"city":"UnknownCity"}))

    def test_weather_conflict(self):
        self.assertFalse(self.valid({
            "city":"Sahiwal",
            "temperature":25,
        }))

    def test_manual_weather(self):
        self.assertTrue(self.valid({"temperature":25}))

    def test_high_temperature(self):
        self.assertFalse(self.valid({"temperature":100}))

    def test_low_temperature(self):
        self.assertFalse(self.valid({"temperature":-60}))

    def test_limit(self):
        self.assertTrue(self.valid({"limit":10}))

    def test_limit_exceeded(self):
        self.assertFalse(self.valid({"limit":11}))

    def test_limit_zero(self):
        self.assertFalse(self.valid({"limit":0}))

    def test_invalid_item(self):
        self.assertFalse(self.valid({"item_id":0}))

    def test_profile(self):
        self.assertTrue(self.valid({"use_profile":True}))

    def test_default_profile_disabled(self):
        serializer = ShoppingSerializer(data={})
        self.assertTrue(serializer.is_valid())
        self.assertFalse(serializer.validated_data["use_profile"])

    def test_config_route(self):
        match = resolve(
            "/api/digital-wardrobe/shopping/config/"
        )
        self.assertEqual(match.url_name,"shopping-config")

    def test_recommend_route(self):
        match = resolve(
            "/api/digital-wardrobe/shopping/recommend/"
        )
        self.assertEqual(
            match.url_name,
            "shopping-recommend",
        )

    def test_rate(self):
        self.assertEqual(ShoppingThrottle.rate,"20/minute")


class ShoppingAPITests(SimpleTestCase):

    def setUp(self):

        self.factory = APIRequestFactory()

        self.customer = SimpleNamespace(
            pk=987654,
            id=987654,
            role="CUSTOMER",
            is_authenticated=True,
            is_active=True,
            is_staff=False,
            is_superuser=False,
        )

        self.admin = SimpleNamespace(
            pk=987655,
            id=987655,
            role="ADMIN",
            is_authenticated=True,
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )

        throttle = patch.object(
            ShoppingThrottle,
            "allow_request",
            return_value=True,
        )

        throttle.start()
        self.addCleanup(throttle.stop)

    def request(self,data,user=None):
        request = self.factory.post(
            "/api/digital-wardrobe/shopping/recommend/",
            data,
            format="json",
        )

        if user is not None:
            force_authenticate(request,user=user)

        return ShoppingRecommendationView.as_view()(request)

    def test_anonymous(self):
        response = self.request({})
        self.assertIn(response.status_code,[401,403])

    def test_admin_blocked(self):
        response = self.request({},self.admin)
        self.assertEqual(response.status_code,403)

    def test_customer_config(self):
        request = self.factory.get(
            "/api/digital-wardrobe/shopping/config/"
        )
        force_authenticate(request,user=self.customer)

        response = ShoppingConfigView.as_view()(request)

        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data["currency"],"PKR")
        self.assertIn("Sahiwal",response.data["cities"])

    def test_invalid_input(self):
        response = self.request(
            {"budget":-1},
            self.customer,
        )
        self.assertEqual(response.status_code,400)

    @patch("apps.digital_wardrobe.shopping_views.recommend_shopping")
    def test_success(self,mock_engine):

        mock_engine.return_value = {
            "success":True,
            "recommendations":{},
        }

        response = self.request(
            {"gender":"MEN","budget":5000},
            self.customer,
        )

        self.assertEqual(response.status_code,200)
        self.assertEqual(
            response["Cache-Control"],
            "private, no-store",
        )

        self.assertIs(
            mock_engine.call_args.kwargs["user"],
            self.customer,
        )

    @patch("apps.digital_wardrobe.shopping_views.recommend_shopping")
    def test_owner_injection_ignored(self,mock_engine):

        mock_engine.return_value = {"success":True}

        response = self.request(
            {"owner":1,"user":1,"user_id":1},
            self.customer,
        )

        self.assertEqual(response.status_code,200)
        self.assertIs(
            mock_engine.call_args.kwargs["user"],
            self.customer,
        )

    @patch("apps.digital_wardrobe.shopping_views.recommend_shopping")
    def test_manual_weather(self,mock_engine):

        mock_engine.return_value = {"success":True}

        response = self.request(
            {"temperature":25},
            self.customer,
        )

        self.assertEqual(response.status_code,200)
        self.assertEqual(
            response.data["weather"]["temperature"],
            25,
        )

    @patch("apps.digital_wardrobe.shopping_views.recommend_shopping")
    @patch("apps.digital_wardrobe.shopping_views.get_live_weather")
    def test_live_weather(self,mock_weather,mock_engine):

        mock_weather.return_value = {
            "city":"Sahiwal",
            "temperature":15,
            "mode":"live",
        }

        mock_engine.return_value = {"success":True}

        response = self.request(
            {"city":"Sahiwal"},
            self.customer,
        )

        self.assertEqual(response.status_code,200)
        self.assertEqual(
            mock_engine.call_args.kwargs["temperature"],
            15,
        )

    @patch("apps.digital_wardrobe.shopping_views.recommend_shopping")
    def test_unavailable_item(self,mock_engine):

        mock_engine.side_effect = ValueError(
            "Selected wardrobe item is unavailable."
        )

        response = self.request(
            {"item_id":999},
            self.customer,
        )

        self.assertEqual(response.status_code,400)
