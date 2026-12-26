import base64
import io
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIRequestFactory, force_authenticate

from .history import History, HistoryDelete, HistoryImage, ticket
from .models import SavedTryOn


@override_settings(CACHES={"default":{"BACKEND":"django.core.cache.backends.locmem.LocMemCache",
                                      "LOCATION":"isolated-tryon-history"}})
class HistoryTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.storage = FileSystemStorage(location=self.tmp.name)
        field = SavedTryOn._meta.get_field("image")
        p = patch.object(field, "storage", self.storage)
        p.start()
        self.addCleanup(p.stop)
        User = get_user_model()
        self.a, self.b = [User.objects.create(username=n, email=n+"@example.com")
                          for n in ("lookone", "looktwo")]
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "blue").save(buf, format="JPEG")
        self.raw = buf.getvalue()
        self.token = ticket(self.a, SimpleNamespace(pk=19, name="Kurta", slug="kurta"),
                            "data:image/jpeg;base64," + base64.b64encode(self.raw).decode())
        self.factory = APIRequestFactory()

    def call(self, view, user, method="get", **kwargs):
        req = getattr(self.factory, method)("/", **kwargs.pop("params", {}))
        if user:
            force_authenticate(req, user=user)
        return view.as_view()(req, **kwargs)

    def save(self, user=None, raw=None, token=None):
        return self.call(History, user or self.a, "post", params={"format":"multipart",
            "data":{"result":SimpleUploadedFile("look.jpg", raw or self.raw),
                    "ticket":token or self.token}})

    def test_anonymous(self):
        self.assertIn(self.call(History, None).status_code, (401,403))

    def test_duplicate(self):
        self.assertEqual(self.save().status_code, 201)
        self.assertEqual(self.save().status_code, 200)
        self.assertEqual(SavedTryOn.objects.count(), 1)

    def test_foreign_ticket(self):
        self.assertEqual(self.save(self.b).status_code, 403)

    def test_changed_image(self):
        self.assertEqual(self.save(raw=b"altered").status_code, 400)

    def test_invalid_ticket(self):
        self.assertEqual(self.save(token="fake").status_code, 400)

    def test_expiry(self):
        with patch("django.core.signing.time.time", return_value=9999999999):
            self.assertEqual(self.save().status_code, 410)

    def test_owner_only(self):
        pk = self.save().data["id"]
        self.assertEqual(self.call(History, self.b).data["items"], [])
        self.assertEqual(self.call(HistoryImage, self.b, pk=pk).status_code, 404)
        self.assertEqual(self.call(HistoryDelete, self.b, "delete", pk=pk).status_code, 404)
        response = self.call(HistoryImage, self.a, pk=pk)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), self.raw)
        response.close()

    def test_cleanup(self):
        pk = self.save().data["id"]
        name = SavedTryOn.objects.get(pk=pk).image.name
        self.assertTrue(self.storage.exists(name))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.call(HistoryDelete, self.a, "delete", pk=pk).status_code, 204)
        self.assertFalse(self.storage.exists(name))

    def test_wardrobe_link(self):
        from .history import WardrobeLink

        pk = self.save().data["id"]

        for method in ("put", "delete"):
            self.assertEqual(
                self.call(
                    WardrobeLink,
                    self.b,
                    method,
                    pk=pk,
                ).status_code,
                404,
            )

            self.assertIn(
                self.call(
                    WardrobeLink,
                    None,
                    method,
                    pk=pk,
                ).status_code,
                (401, 403),
            )

        for method in ("put", "put", "delete", "delete"):
            result = self.call(
                WardrobeLink,
                self.a,
                method,
                pk=pk,
            )

            self.assertEqual(result.status_code, 200)

            item = self.call(
                History,
                self.a
            ).data["items"][0]

            self.assertEqual(
                item["in_wardrobe"],
                method == "put",
            )

        self.assertEqual(
            SavedTryOn.objects.count(),
            1,
        )

        self.assertTrue(
            self.storage.exists(
                SavedTryOn.objects.get(pk=pk).image.name
            )
        )

    def test_limit(self):
        with patch("apps.virtual_tryon.history.MAX_LOOKS", 0):
            self.assertEqual(self.save().status_code, 409)
