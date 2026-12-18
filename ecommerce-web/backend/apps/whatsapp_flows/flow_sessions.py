import hashlib
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import WhatsAppFlowSession


FLOW_TOKEN_TTL_MINUTES = 15


def token_digest(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def create_flow_session(phone_number_id, wa_id):
    phone_number_id = str(phone_number_id)
    wa_id = str(wa_id)

    if not phone_number_id.isdecimal():
        raise ValueError("Invalid business phone ID")

    if not wa_id.isdecimal():
        raise ValueError("Invalid WhatsApp customer ID")

    if not 1 <= len(phone_number_id) <= 64:
        raise ValueError("Invalid business phone ID length")

    if not 7 <= len(wa_id) <= 32:
        raise ValueError("Invalid customer ID length")

    token = secrets.token_urlsafe(32)

    WhatsAppFlowSession.objects.create(
        token_digest=token_digest(token),
        phone_number_id=phone_number_id,
        wa_id=wa_id,
        expires_at=timezone.now() + timedelta(
            minutes=FLOW_TOKEN_TTL_MINUTES
        ),
    )

    return token


def get_valid_flow_session(token):
    if not isinstance(token, str):
        return None

    if not 32 <= len(token) <= 128:
        return None

    return WhatsAppFlowSession.objects.filter(
        token_digest=token_digest(token),
        expires_at__gt=timezone.now(),
        is_used=False,
    ).first()


def consume_flow_session(token):
    with transaction.atomic():
        session = (
            WhatsAppFlowSession.objects
            .select_for_update()
            .filter(
                token_digest=token_digest(token),
                expires_at__gt=timezone.now(),
                is_used=False,
            )
            .first()
        )

        if session is None:
            return None

        session.is_used = True
        session.save(update_fields=["is_used"])

        return session
