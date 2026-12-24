import math

import httpx

from django.core.cache import cache

from .engine import temperature_category
from .services import personalized_fabric_recommendations


WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

CACHE_SECONDS = 900


CITIES = {
    "Sahiwal": (30.66595, 73.10186),
    "Lahore": (31.5204, 74.3587),
    "Karachi": (24.8607, 67.0011),
    "Islamabad": (33.6844, 73.0479),
    "Rawalpindi": (33.5651, 73.0169),
    "Faisalabad": (31.4504, 73.1350),
    "Multan": (30.1575, 71.5249),
    "Peshawar": (34.0151, 71.5249),
    "Quetta": (30.1798, 66.9750),
    "Gujranwala": (32.1877, 74.1945),
    "Sialkot": (32.4945, 74.5229),
    "Bahawalpur": (29.3956, 71.6836),
    "Okara": (30.8138, 73.4534),
    "Chichawatni": (30.5301, 72.6916),
    "Pakpattan": (30.3410, 73.3866),
    "Vehari": (30.0452, 72.3489),
    "Khanewal": (30.3017, 71.9321),
    "Sargodha": (32.0836, 72.6711),
    "Hyderabad": (25.3960, 68.3578),
    "Murree": (33.9070, 73.3943),
}


CITY_INDEX = {
    name.casefold(): name
    for name in CITIES
}


class WeatherUnavailable(Exception):
    pass


def resolve_city(city):

    if not isinstance(city, str):
        raise ValueError("Select a valid city.")

    normalized = city.strip().casefold()

    name = CITY_INDEX.get(normalized)

    if not name:
        raise ValueError("Unsupported city.")

    return name


def weather_description(code):

    if code == 0:
        return "Clear sky"

    if code in (1, 2, 3):
        return "Partly cloudy or overcast"

    if code in (45, 48):
        return "Fog"

    if code in (51, 53, 55, 56, 57):
        return "Drizzle"

    if code in (61, 63, 65, 66, 67):
        return "Rain"

    if code in (71, 73, 75, 77, 85, 86):
        return "Snow"

    if code in (80, 81, 82):
        return "Rain showers"

    if code in (95, 96, 99):
        return "Thunderstorm"

    return "Other conditions"


def checked_number(value, minimum, maximum):

    if isinstance(value, bool):
        raise ValueError("Invalid weather value.")

    number = float(value)

    if (
        not math.isfinite(number)
        or number < minimum
        or number > maximum
    ):
        raise ValueError("Invalid weather value.")

    return number


def get_live_weather(city):

    city = resolve_city(city)

    key = "nexamart_weather_v1_" + city.casefold()

    try:
        cached = cache.get(key)
    except Exception:
        cached = None

    if cached is not None:
        return {
            **cached,
            "cached": True,
        }

    latitude, longitude = CITIES[city]

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": (
            "temperature_2m,"
            "relative_humidity_2m,"
            "apparent_temperature,"
            "weather_code,"
            "wind_speed_10m"
        ),
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "timezone": "Asia/Karachi",
    }

    try:

        response = httpx.get(
            WEATHER_URL,
            params=params,
            timeout=8.0,
            follow_redirects=False,
        )

        response.raise_for_status()

        payload = response.json()

        current = payload["current"]

        temperature = checked_number(
            current["temperature_2m"], -50, 60
        )

        feels_like = checked_number(
            current["apparent_temperature"], -100, 100
        )

        humidity = checked_number(
            current["relative_humidity_2m"], 0, 100
        )

        wind = checked_number(
            current["wind_speed_10m"], 0, 500
        )

        weather_code = int(current["weather_code"])

        result = {
            "city": city,
            "country": "Pakistan",
            "temperature": temperature,
            "feels_like": feels_like,
            "humidity": humidity,
            "wind_speed": wind,
            "weather_code": weather_code,
            "condition": weather_description(weather_code),
            "temperature_category": temperature_category(
                temperature
            ),
            "observed_at": current["time"],
            "timezone": "Asia/Karachi",
            "source": "Open-Meteo",
            "source_url": "https://open-meteo.com/",
            "mode": "live",
            "cached": False,
        }

    except (
        httpx.HTTPError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
    ) as exc:

        raise WeatherUnavailable(
            "Live weather is temporarily unavailable. "
            "Enter temperature manually."
        ) from exc

    try:
        cache.set(key, result, CACHE_SECONDS)
    except Exception:
        pass

    return result


def manual_weather(temperature):

    category = temperature_category(temperature)

    return {
        "city": None,
        "country": None,
        "temperature": float(temperature),
        "feels_like": None,
        "humidity": None,
        "wind_speed": None,
        "condition": "Manual temperature",
        "temperature_category": category,
        "source": "Customer input",
        "mode": "manual",
        "cached": False,
    }


def weather_fabric_recommendations(
    *,
    user,
    city="",
    temperature=None,
    use_profile=False,
    **preferences,
):

    if (
        not user
        or not user.is_authenticated
        or user.role != "CUSTOMER"
    ):
        raise ValueError("Customer authentication required.")

    if temperature is not None:

        weather = manual_weather(temperature)

    elif city:

        weather = get_live_weather(city)

    else:

        raise ValueError(
            "Select a city or enter a temperature."
        )

    effective_temperature = weather["temperature"]

    if weather.get("feels_like") is not None:

        if -50 <= weather["feels_like"] <= 60:
            effective_temperature = weather["feels_like"]

    result = personalized_fabric_recommendations(
        user=user,
        temperature=effective_temperature,
        use_profile=use_profile,
        **preferences,
    )

    result["weather"] = weather

    result["recommendation_temperature"] = (
        effective_temperature
    )

    result["weather_guidance"] = []

    if effective_temperature >= 35:
        result["weather_guidance"].append(
            "Consider lightweight, loose-fitting garments "
            "with minimal lining."
        )

    if effective_temperature < 15:
        result["weather_guidance"].append(
            "Consider insulating fabrics and additional layers."
        )

    humidity = weather.get("humidity")

    if humidity is not None and humidity >= 70:
        result["weather_guidance"].append(
            "Humidity is high. Consider breathable or "
            "quick-drying clothing."
        )

    if weather.get("weather_code") in (
        51, 53, 55, 56, 57,
        61, 63, 65, 66, 67,
        80, 81, 82,
    ):
        result["weather_guidance"].append(
            "Rain is indicated. Consider practical outerwear "
            "and protect delicate garments."
        )

    return result
