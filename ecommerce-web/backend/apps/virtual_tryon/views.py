import os
from PIL import UnidentifiedImageError, Image
from django.shortcuts import get_object_or_404
from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, FormParser

from apps.products.models import Product
from .services import encode_image, generate_tryon


class TryOnStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "enabled": bool(os.environ.get("FASHN_API_KEY", "").strip()),
            "provider": "FASHN AI",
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

        limit_key = f"virtual-tryon:{request.user.pk}"

        if not cache.add(limit_key, True, timeout=120):
            return Response({
                "error": "Please wait before generating another image."
            }, status=429)

        try:
            output = generate_tryon(person_image, garment_image)

        except Exception:
            return Response({
                "error": "AI generation unavailable. Please try again later."
            }, status=502)

        response = Response({
            "success": True,
            "product_id": product.pk,
            "product_name": product.name,
            "result_image": output,
        })

        response["Cache-Control"] = "no-store"
        return response
