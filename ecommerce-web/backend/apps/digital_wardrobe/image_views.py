from .color_detection import detect_colors

from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import (
    IsAuthenticated,
    BasePermission,
)
from rest_framework.parsers import MultiPartParser
from rest_framework.throttling import UserRateThrottle

from .models import WardrobeItem

from .image_processing import (
    process_wardrobe_image,
    WardrobeImageError,
)

from .signals import (
    schedule_private_delete,
    remove_private_file,
)


class WardrobeCustomerPermission(BasePermission):

    def has_permission(self, request, view):

        return (
            request.user.is_authenticated
            and str(
                getattr(request.user, "role", "")
            ).upper() == "CUSTOMER"
        )


class WardrobeImageThrottle(UserRateThrottle):

    scope = "wardrobe_image_access"
    rate = "180/minute"


class WardrobeUploadThrottle(UserRateThrottle):

    scope = "wardrobe_image_upload"
    rate = "15/minute"


class WardrobeImageView(APIView):

    permission_classes = [
        IsAuthenticated,
        WardrobeCustomerPermission,
    ]

    parser_classes = [
        MultiPartParser,
    ]

    def get_throttles(self):

        if self.request.method in ("POST", "PUT"):
            return [WardrobeUploadThrottle()]

        return [WardrobeImageThrottle()]

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

        response["Cache-Control"] = (
            "private, no-store, max-age=0"
        )

        response["X-Content-Type-Options"] = "nosniff"

        return response

    def get_item(self, request, pk, lock=False):

        queryset = WardrobeItem.objects.filter(
            owner=request.user
        )

        if lock:
            queryset = queryset.select_for_update()

        return get_object_or_404(
            queryset,
            pk=pk,
        )

    def get(self, request, pk):

        item = self.get_item(request, pk)

        if not item.image:
            raise Http404

        try:

            image_file = item.image.storage.open(
                item.image.name,
                "rb",
            )

        except FileNotFoundError:
            raise Http404

        response = FileResponse(
            image_file,
            content_type="image/webp",
            as_attachment=False,
            filename="wardrobe.webp",
        )

        return response

    def post(self, request, pk):

        self.get_item(request, pk)

        uploads = request.FILES.getlist("image")

        if len(uploads) != 1:

            return Response(
                {
                    "error": (
                        "Upload exactly one image."
                    )
                },
                status=400,
            )

        try:

            processed = process_wardrobe_image(
                uploads[0]
            )

        except WardrobeImageError as exc:

            return Response(
                {"error": str(exc)},
                status=400,
            )

        try:

            analysis = detect_colors(
                processed["file"]
            )

        except (ValueError, OSError):

            analysis = {
                "dominant_color": None,
                "colors": [],
                "matching_colors": [],
                "method": "unavailable",
                "warnings": [
                    "Automatic color detection unavailable. "
                    "Please enter the color manually."
                ],
            }

        new_name = None

        try:

            with transaction.atomic():

                item = self.get_item(
                    request,
                    pk,
                    lock=True,
                )

                old_name = (
                    item.image.name
                    if item.image else None
                )

                item.image.save(
                    "wardrobe.webp",
                    processed["file"],
                    save=False,
                )

                new_name = item.image.name

                item.detected_colors = analysis["colors"]

                if (
                    item.color_source
                    != WardrobeItem.ColorSource.MANUAL
                ):

                    dominant = analysis.get("dominant_color")

                    if dominant:

                        item.color_name = dominant["name"]
                        item.color_hex = dominant["hex"]

                        item.color_source = (
                            WardrobeItem.ColorSource.AUTOMATIC
                        )

                    else:

                        item.color_name = ""
                        item.color_hex = ""

                        item.color_source = (
                            WardrobeItem.ColorSource.UNKNOWN
                        )

                item.save(
                    update_fields=[
                        "image",
                        "detected_colors",
                        "color_name",
                        "color_hex",
                        "color_source",
                        "updated_at",
                    ]
                )

                if old_name and old_name != new_name:

                    schedule_private_delete(
                        old_name
                    )

        except Exception:

            if new_name:
                remove_private_file(new_name)

            raise

        return Response({
            "success": True,
            "message": "Wardrobe photo saved.",
            "item_id": item.pk,
            "has_image": True,
            "color_analysis": analysis,
            "color_name": item.color_name,
            "color_hex": item.color_hex,
            "color_source": item.color_source,
            "format": processed["format"],
            "width": processed["width"],
            "height": processed["height"],
            "original_bytes": processed["original_bytes"],
            "processed_bytes": processed["processed_bytes"],
        })

    def put(self, request, pk):
        return self.post(request, pk)

    def delete(self, request, pk):

        with transaction.atomic():

            item = self.get_item(
                request,
                pk,
                lock=True,
            )

            old_name = (
                item.image.name
                if item.image else None
            )

            item.image = ""
            item.detected_colors = []

            if (
                item.color_source
                == WardrobeItem.ColorSource.AUTOMATIC
            ):

                item.color_name = ""
                item.color_hex = ""

                item.color_source = (
                    WardrobeItem.ColorSource.UNKNOWN
                )

            item.save(
                update_fields=[
                    "image",
                    "detected_colors",
                    "color_name",
                    "color_hex",
                    "color_source",
                    "updated_at",
                ]
            )

            schedule_private_delete(
                old_name
            )

        return Response({
            "success": True,
            "message": "Wardrobe image removed.",
            "item_id": item.pk,
            "has_image": False,
        })
