import base64
import hashlib
import io
import logging

from PIL import Image
from django.contrib.auth import get_user_model
from django.core import signing
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .models import SavedTryOn

SALT = "virtual-tryon.history.v1"
MAX_BYTES = 10 * 1024 * 1024
MAX_LOOKS = 50
logger = logging.getLogger(__name__)


def ticket(user, product, data_uri):
    raw = base64.b64decode(data_uri.split(",", 1)[1], validate=True)
    return signing.dumps({
        "owner": str(user.pk), "product": product.pk, "slug": product.slug,
        "name": product.name, "digest": hashlib.sha256(raw).hexdigest()
    }, salt=SALT)


def describe(row):
    return {"id": str(row.pk), "product_id": row.product_id,
            "name": row.product_name, "slug": row.product_slug,
            "created_at": row.created_at, "format": row.format, "in_wardrobe": row.in_wardrobe}


class SaveThrottle(UserRateThrottle):
    scope = "tryon_history_save"
    rate = "12/minute"

    def allow_request(self, request, view):
        return request.method != "POST" or super().allow_request(request, view)


class PrivateView(APIView):
    permission_classes = [IsAuthenticated]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    def owned(self, pk):
        return get_object_or_404(SavedTryOn, pk=pk, owner=self.request.user)


class History(PrivateView):
    parser_classes = [MultiPartParser]
    throttle_classes = [SaveThrottle]

    def get(self, request):
        rows = SavedTryOn.objects.filter(owner=request.user)[:MAX_LOOKS]
        return Response({"items": [describe(r) for r in rows], "limit": MAX_LOOKS})

    def post(self, request):
        token = request.data.get("ticket")
        if not isinstance(token, str) or len(token) > 8192:
            return Response({"error": "Missing save ticket."}, status=400)
        try:
            data = signing.loads(token, salt=SALT, max_age=3600)
        except signing.SignatureExpired:
            return Response({"error": "Save window expired. Download the preview instead."}, status=410)
        except signing.BadSignature:
            return Response({"error": "Invalid save ticket."}, status=400)
        if data["owner"] != str(request.user.pk):
            return Response({"error": "This preview belongs to another account."}, status=403)
        file = request.FILES.get("result")
        if not file or file.size > MAX_BYTES:
            return Response({"error": "Select a generated result up to 10 MB."}, status=400)
        raw = file.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES or hashlib.sha256(raw).hexdigest() != data["digest"]:
            return Response({"error": "The image does not match this preview."}, status=400)
        try:
            with Image.open(io.BytesIO(raw)) as image:
                fmt = (image.format or "").lower()
                if fmt not in ("jpeg", "png") or image.width * image.height > 20000000:
                    raise ValueError()
                image.verify()
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            return Response({"error": "Invalid preview image."}, status=400)

        row = SavedTryOn(owner=request.user, product_id=data["product"],
                         product_name=data["name"], product_slug=data["slug"],
                         digest=data["digest"], format=fmt)
        try:
            with transaction.atomic():
                get_user_model().objects.select_for_update().get(pk=request.user.pk)
                rows = SavedTryOn.objects.filter(owner=request.user)
                same = rows.filter(product_id=row.product_id, digest=row.digest).first()
                if same:
                    return Response(describe(same))
                if rows.count() >= MAX_LOOKS:
                    return Response({"error": "History is full. Delete a saved look first."}, status=409)
                row.image.save("look." + fmt, ContentFile(raw), save=False)
                row.save(force_insert=True)
        except Exception:
            if row.image and row.image._committed:
                row.image.storage.delete(row.image.name)
            logger.error("Could not persist try-on result")
            return Response({"error": "Save failed. Keep your preview open and retry."}, status=503)
        return Response(describe(row), status=201)


class HistoryImage(PrivateView):
    def get(self, request, pk):
        row = self.owned(pk)
        try:
            stream = row.image.open("rb")
        except FileNotFoundError:
            raise Http404
        return FileResponse(stream, content_type="image/" + row.format,
                            filename=f"look-{pk}.{row.format}")


class WardrobeLink(PrivateView):

    def change(self, pk, value):
        row = self.owned(pk)
        row.in_wardrobe = value
        row.save(update_fields=["in_wardrobe"])
        return Response(describe(row))

    def put(self, request, pk):
        return self.change(pk, True)

    def delete(self, request, pk):
        return self.change(pk, False)


class HistoryDelete(PrivateView):
    def delete(self, request, pk):
        self.owned(pk).delete()
        return Response(status=204)
