import logging

from PIL import Image

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.throttling import UserRateThrottle

from .personal_color_engine import analyze_personal_colors
from .product_matching import match_products
from .outfit_engine import generate_outfits


logger = logging.getLogger(__name__)


class ColorAdvisorThrottle(UserRateThrottle):

    scope = "color_advisor"
    rate = "10/minute"


class ColorAdvisorView(APIView):

    permission_classes = [IsAuthenticated]

    throttle_classes = [
        ColorAdvisorThrottle
    ]

    parser_classes = [
        MultiPartParser,
        FormParser
    ]

    def finalize_response(
        self, request, response, *args, **kwargs
    ):

        response = super().finalize_response(
            request, response, *args, **kwargs
        )

        response["Cache-Control"] = "no-store"

        return response

    def post(self, request):

        gender = str(
            request.data.get("gender", "")
        ).strip().upper()

        if gender not in (
            "", "MEN", "WOMEN", "UNISEX"
        ):
            return Response({
                "error": "Invalid clothing category."
            }, status=400)

        photo = request.FILES.get("photo")

        if photo is None:

            return Response({
                "error": "Please upload a clear portrait."
            }, status=400)

        consent = str(
            request.data.get("consent", "")
        ).lower()

        if consent != "true":

            return Response({
                "error": "Photo analysis consent is required."
            }, status=400)

        if photo.size > 10 * 1024 * 1024:

            return Response({
                "error": "Maximum photo size is 10 MB."
            }, status=400)

        try:

            result = analyze_personal_colors(photo)

        except ValueError as exc:

            return Response({
                "error": str(exc)
            }, status=400)

        except (
            OSError,
            Image.DecompressionBombError
        ):

            return Response({
                "error": "Unable to decode photo. Use JPG, PNG or WEBP."
            }, status=400)

        except Exception:

            logger.error(
                "Color Advisor analysis failed."
            )

            return Response({
                "error": "Photo analysis is temporarily unavailable."
            }, status=503)

        try:

            products = match_products(
                result["palettes"],
                gender=gender,
                limit=24
            )

            outfits = generate_outfits(
                result["palettes"]
            )

        except Exception:

            logger.error(
                "Color Advisor recommendations failed."
            )

            return Response({
                "error": "Unable to generate recommendations."
            }, status=503)

        return Response({

            "success": True,

            "version": "2.0",

            "engine": "NexaMart Personal Color Studio Pro",

            **result,

            "products": products,

            "outfits": outfits,

            "statistics": {

                "master_colors": result[
                    "master_library_size"
                ],

                "palette_categories": result[
                    "total_palette_categories"
                ],

                "personalized_colors": result[
                    "total_unique_colors"
                ],

                "matched_products": len(products),

                "outfit_combinations": len(outfits),

                "seasonal_profiles_supported": 12,

            },

            "privacy": {
                "processing": "Local CPU",
                "external_ai_provider": False,
                "photo_saved_by_advisor": False,
            },

        }, status=200)
