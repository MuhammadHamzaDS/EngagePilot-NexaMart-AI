import os
from PIL import UnidentifiedImageError, Image
from django.shortcuts import get_object_or_404
from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser

from apps.products.models import Product
from .services import encode_image, generate_tryon, TryOnError
from .generation_guard import (
    acquire,
    finish,
    remaining,
    SUCCESS_SECONDS,
    UNKNOWN_SECONDS,
)


from .history import ticket


from .quota import usage, limited_generate

class TryOnStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "enabled": bool(os.environ.get("FASHN_API_KEY", "").strip()),
            "provider": "FASHN AI",
            "daily_usage": usage(request.user.pk),
            "retry_after": remaining(request.user.pk),
        })


class VirtualTryOnView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, product_id):
        if not os.environ.get("FASHN_API_KEY", "").strip():
            return Response({
                "error": "Virtual Try-On provider is not configured."
            }, status=503)

        if str(request.data.get("consent", "")).lower() != "true":
            return Response({
                "error": "Photo processing consent is required."
            }, status=400)

        product = get_object_or_404(
            Product,
            pk=product_id,
            is_active=True,
            category__is_active=True,
        )

        if product.gender not in ("MEN", "WOMEN", "UNISEX"):
            return Response({
                "error": "Try-On is unavailable for this product."
            }, status=400)

        photo = request.FILES.get("photo")
        garment = product.images.order_by("-is_primary", "id").first()

        if not photo:
            return Response({"error": "Upload your photo."}, status=400)

        if not garment:
            return Response({
                "error": "Product image is unavailable."
            }, status=400)

        try:
            person_image = encode_image(photo)

            with garment.image.open("rb") as file:
                garment_image = encode_image(file)

        except (ValueError, OSError, UnidentifiedImageError,
                Image.DecompressionBombError):
            return Response({
                "error": "Invalid or unsupported image."
            }, status=400)

        user_id = request.user.pk
        token = acquire(user_id)

        if not token:
            wait = max(1, remaining(user_id))

            response = Response({
                "error": "A previous try-on is processing or cooling down.",
                "retry_after": wait,
            }, status=429)

            response["Retry-After"] = str(wait)
            response["Cache-Control"] = "no-store"
            return response

        try:
            output = limited_generate(
                request.user.pk, generate_tryon,
                person_image,
                garment_image,
            )

        except TryOnError as exc:
            finish(user_id, token, exc.wait)

            response = Response({
                "error": str(exc),
                "retry_after": exc.wait,
            }, status=exc.status)

            if exc.wait:
                response["Retry-After"] = str(exc.wait)

            response["Cache-Control"] = "no-store"
            return response

        except Exception as exc:
            import logging

            logging.getLogger(__name__).error(
                "Try-on unexpected failure type=%s",
                type(exc).__name__,
            )

            finish(user_id, token, UNKNOWN_SECONDS)

            return Response({
                "error": (
                    "Unable to verify the generation result. "
                    "Please check generation history."
                ),
                "retry_after": UNKNOWN_SECONDS,
            }, status=502)

        finish(user_id, token, SUCCESS_SECONDS)

        response = Response({
            "success": True,
            "product_id": product.pk,
            "product_name": product.name,
            "result_image": output,
            "save_ticket": ticket(request.user, product, output),
            "retry_after": SUCCESS_SECONDS,
        })

        response["Cache-Control"] = "no-store"
        return response
