"""Human account linking plus machine-authenticated WhatsApp lookup."""
import hashlib
import hmac
import secrets
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from .models import WhatsAppLinkCode, WhatsAppCustomerLink
from .views import EngagePilotAPIView


def digest_code(code: str) -> str:
    return hmac.new(str(settings.SECRET_KEY).encode(), code.upper().encode(), hashlib.sha256).hexdigest()


def valid_phone_id(request) -> bool:
    try:
        expected = str(UUID(str(settings.ENGAGEPILOT_CONNECTION_ID)))
        supplied = str(UUID(str(request.auth["connection_id"])))
        return hmac.compare_digest(expected, supplied)
    except (TypeError, KeyError, ValueError):
        return False


class WhatsAppLinkCodeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        if not isinstance(user, User) or not user.is_active or user.role != User.Role.CUSTOMER:
            return Response({"detail": "A signed-in customer is required."}, status=403)
        opt_in = request.data.get("notifications_opt_in", False)
        if not isinstance(opt_in, bool):
            raise serializers.ValidationError({"notifications_opt_in": "Must be true or false."})
        # Only code is shown to the authenticated customer; it is never logged.
        code = secrets.token_urlsafe(12).upper()
        expires_at = timezone.now() + timedelta(minutes=10)
        WhatsAppLinkCode.objects.update_or_create(customer=user, defaults={
            "digest": digest_code(code), "expires_at": expires_at,
            "notifications_opt_in": opt_in,
        })
        return Response({"link_instruction": "Send LINK followed by this code to the business WhatsApp number.",
                         "code": code, "expires_at": expires_at, "notifications_opt_in": opt_in})


class WhatsAppLinkStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        links = WhatsAppCustomerLink.objects.filter(customer=request.user)
        return Response({"linked": links.exists(),
                         "notifications_opt_in": links.filter(notifications_opt_in=True).exists()})


class WhatsAppLinkRevokeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        WhatsAppCustomerLink.objects.filter(customer=request.user).delete()
        WhatsAppLinkCode.objects.filter(customer=request.user).delete()
        return Response({"status": "unlinked"})


class WhatsAppIdentityView(EngagePilotAPIView):
    """Only the service connection may query/bind the Meta-signature-authenticated sender."""

    def post(self, request):
        if not valid_phone_id(request):
            return Response({"detail": "Wrong connection."}, status=403)
        phone_id = str(request.data.get("phone_number_id", ""))
        wa_id = str(request.data.get("wa_id", ""))
        if not phone_id.isdecimal() or len(phone_id) > 64 or not wa_id.isdecimal() or len(wa_id) > 32:
            raise serializers.ValidationError({"detail": "Invalid WhatsApp identity."})
        link = WhatsAppCustomerLink.objects.filter(phone_number_id=phone_id, wa_id=wa_id).select_related("customer").first()
        if (link is None or not link.customer.is_active or
                link.customer.role != User.Role.CUSTOMER):
            return Response({"linked": False})
        return Response({"linked": True, "verified_customer_id": f"customer:{link.customer_id}"})


class WhatsAppBindView(EngagePilotAPIView):
    def post(self, request):
        if not valid_phone_id(request):
            return Response({"detail": "Wrong connection."}, status=403)
        phone_id = str(request.data.get("phone_number_id", ""))
        wa_id = str(request.data.get("wa_id", ""))
        code = str(request.data.get("code", "")).strip().upper()
        if not phone_id.isdecimal() or len(phone_id) > 64 or not wa_id.isdecimal() or len(wa_id) > 32 or len(code) > 64:
            raise serializers.ValidationError({"detail": "Invalid WhatsApp link request."})
        try:
            with transaction.atomic():
                pending = WhatsAppLinkCode.objects.select_for_update().filter(digest=digest_code(code), expires_at__gt=timezone.now()).first()
                if pending is None or not pending.customer.is_active or pending.customer.role != User.Role.CUSTOMER:
                    return Response({"linked": False}, status=400)
                if WhatsAppCustomerLink.objects.select_for_update().filter(phone_number_id=phone_id, wa_id=wa_id).exclude(customer=pending.customer).exists():
                    return Response({"detail": "This WhatsApp account is already linked to another customer."}, status=409)
                WhatsAppCustomerLink.objects.update_or_create(phone_number_id=phone_id, wa_id=wa_id, defaults={
                    "customer": pending.customer, "notifications_opt_in": pending.notifications_opt_in,
                })
                pending.delete()
        except IntegrityError:
            return Response({"detail": "Link conflict. Generate a fresh code."}, status=409)
        return Response({"linked": True})
