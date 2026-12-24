from unittest.mock import patch, Mock

import httpx

from django.test import SimpleTestCase

from .weather import (
    CITIES,
    resolve_city,
    weather_description,
    get_live_weather,
    manual_weather,
    WeatherUnavailable,
)


class WeatherEngineTests(SimpleTestCase):

    def setUp(self):

        self.response = Mock()

        self.response.json.return_value = {
            "current": {
                "temperature_2m": 37,
                "apparent_temperature": 41,
                "relative_humidity_2m": 75,
                "wind_speed_10m": 10,
                "weather_code": 2,
                "time": "2026-06-01T12:00",
            }
        }

    def test_city_count(self):
        self.assertEqual(len(CITIES), 20)

    def test_sahiwal(self):
        self.assertEqual(resolve_city("Sahiwal"), "Sahiwal")

    def test_city_case(self):
        self.assertEqual(resolve_city(" LAHORE "), "Lahore")

    def test_invalid_city(self):
        with self.assertRaises(ValueError):
            resolve_city("Invalid City")

    def test_manual_hot(self):
        result = manual_weather(42)
        self.assertEqual(result["temperature_category"], "HOT")

    def test_manual_cold(self):
        result = manual_weather(5)
        self.assertEqual(result["temperature_category"], "COLD")

    def test_invalid_temperature(self):
        with self.assertRaises(ValueError):
            manual_weather(999)

    def test_clear_weather(self):
        self.assertEqual(weather_description(0), "Clear sky")

    def test_rain(self):
        self.assertEqual(weather_description(61), "Rain")

    def test_thunderstorm(self):
        self.assertEqual(
            weather_description(95),
            "Thunderstorm",
        )

    @patch("apps.fabric_intelligence.weather.cache")
    @patch("apps.fabric_intelligence.weather.httpx.get")
    def test_weather_response(self, get, cache):

        cache.get.return_value = None
        get.return_value = self.response

        result = get_live_weather("Sahiwal")

        self.assertEqual(result["temperature"], 37)
        self.assertEqual(result["feels_like"], 41)
        self.assertEqual(result["humidity"], 75)

        cache.set.assert_called_once()

    @patch("apps.fabric_intelligence.weather.cache")
    @patch("apps.fabric_intelligence.weather.httpx.get")
    def test_cache_hit(self, get, cache):

        cache.get.return_value = {
            "city": "Sahiwal",
            "temperature": 30,
        }

        result = get_live_weather("Sahiwal")

        self.assertTrue(result["cached"])
        get.assert_not_called()

    @patch("apps.fabric_intelligence.weather.cache")
    @patch("apps.fabric_intelligence.weather.httpx.get")
    def test_timeout(self, get, cache):

        cache.get.return_value = None

        get.side_effect = httpx.TimeoutException(
            "Timeout"
        )

        with self.assertRaises(WeatherUnavailable):
            get_live_weather("Sahiwal")

    @patch("apps.fabric_intelligence.weather.cache")
    @patch("apps.fabric_intelligence.weather.httpx.get")
    def test_invalid_response(self, get, cache):

        cache.get.return_value = None

        self.response.json.return_value = {}

        get.return_value = self.response

        with self.assertRaises(WeatherUnavailable):
            get_live_weather("Sahiwal")
