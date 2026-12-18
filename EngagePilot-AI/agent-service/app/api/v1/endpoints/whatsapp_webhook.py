import os
import hmac
import json
import hashlib
import logging

from pathlib import Path
from uuid import UUID

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from app.db.session import AsyncSessionFactory
from app.services.connection_credential import connection_credential_service
from app.connectors.django_commerce import DjangoCommerceConnectorAdapter
from app.services.whatsapp_flow_sender import send_registration_flow
from app.repositories.whatsapp_inbox import whatsapp_inbox_repository


BASE_DIR = Path(__file__).resolve().parents[4]
load_dotenv(BASE_DIR / ".env")

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/whatsapp",
    tags=["WhatsApp"],
)


REGISTRATION_PHRASES = (
    "create account",
    "create my account",
    "create an account",
    "register me",
    "sign me up",
    "sign up",
    "signup",
    "new account",
    "account bana",
    "account bna",
    "account create",
    "account khol",
    "register kar",
    "registration kar",
    "اکاؤنٹ بنا",
    "اکاؤنٹ بناؤ",
    "اکاؤنٹ بنانا",
    "اکاؤنٹ کھول",
    "رجسٹر کرو",
    "رجسٹریشن",
)


def is_registration_request(message: str) -> bool:
    normalized = " ".join(message.lower().split())

    return any(
        phrase in normalized
        for phrase in REGISTRATION_PHRASES
    )


@router.get(
    "/webhook",
    response_class=PlainTextResponse,
)
async def verify_whatsapp_webhook(
    mode: str | None = Query(
        default=None,
        alias="hub.mode",
    ),
    token: str | None = Query(
        default=None,
        alias="hub.verify_token",
    ),
    challenge: str | None = Query(
        default=None,
        alias="hub.challenge",
    ),
):
    expected_token = os.getenv("WHATSAPP_VERIFY_TOKEN")

    if not expected_token:
        logger.error("WHATSAPP_VERIFY_TOKEN missing")
        raise HTTPException(
            status_code=503,
            detail="WhatsApp webhook not configured",
        )

    if (
        mode == "subscribe"
        and token is not None
        and challenge is not None
        and hmac.compare_digest(token, expected_token)
    ):
        logger.info("WhatsApp webhook verified")

        return PlainTextResponse(
            content=challenge,
            status_code=200,
        )

    raise HTTPException(
        status_code=403,
        detail="WhatsApp webhook verification failed",
    )


async def process_registration_request(
    *,
    phone_number_id: str,
    wa_id: str,
):
    connection_id_raw = os.getenv(
        "NEXAMART_CONNECTION_ID",
        "",
    ).strip()

    configured_phone_id = os.getenv(
        "WHATSAPP_PHONE_NUMBER_ID",
        "",
    ).strip()

    if not connection_id_raw:
        raise RuntimeError(
            "NEXAMART_CONNECTION_ID missing",
        )

    if phone_number_id != configured_phone_id:
        raise ValueError(
            "WhatsApp phone number does not match configuration",
        )

    connection_id = UUID(connection_id_raw)

    async with AsyncSessionFactory() as session:
        connection = await (
            connection_credential_service.get_connection(
                session,
                connection_id,
            )
        )

        if (
            not connection.is_active
            or connection.status != "connected"
        ):
            raise RuntimeError(
                "NexaMart connection is not active",
            )

        credentials = await (
            connection_credential_service.get_decrypted_credentials(
                session,
                connection_id=connection_id,
            )
        )

        adapter = DjangoCommerceConnectorAdapter()

        flow_token = await (
            adapter.create_whatsapp_flow_session(
                connection=connection,
                credentials=credentials,
                phone_number_id=phone_number_id,
                wa_id=wa_id,
            )
        )

    await send_registration_flow(
        wa_id=wa_id,
        flow_token=flow_token,
    )

    logger.info(
        "Registration Flow send request completed",
    )


@router.post("/webhook")
async def receive_whatsapp_webhook(request: Request):
    app_secret = os.getenv("META_APP_SECRET")

    if not app_secret:
        raise HTTPException(
            status_code=503,
            detail="Meta app secret not configured",
        )

    body = await request.body()

    signature = request.headers.get(
        "X-Hub-Signature-256",
        "",
    )

    expected_signature = (
        "sha256="
        + hmac.new(
            app_secret.encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
    )

    if not hmac.compare_digest(
        signature,
        expected_signature,
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid webhook signature",
        )

    try:
        payload = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload",
        )

    if (
        not isinstance(payload, dict)
        or payload.get("object")
        != "whatsapp_business_account"
    ):
        raise HTTPException(
            status_code=400,
            detail="Unexpected webhook object",
        )

    launch_enabled = (
        os.getenv(
            "WHATSAPP_FLOW_LAUNCH_ENABLED",
            "false",
        ).strip().lower()
        == "true"
    )

    configured_phone_id = os.getenv(
        "WHATSAPP_PHONE_NUMBER_ID",
        "",
    ).strip()

    for entry in payload.get("entry", []):
        if not isinstance(entry, dict):
            continue

        for change in entry.get("changes", []):
            if not isinstance(change, dict):
                continue

            if change.get("field") != "messages":
                continue

            value = change.get("value", {})

            if not isinstance(value, dict):
                continue

            metadata = value.get("metadata", {})
            if not isinstance(metadata, dict):
                continue

            phone_number_id = str(
                metadata.get("phone_number_id", "")
            )

            if phone_number_id != configured_phone_id:
                logger.warning(
                    "Ignoring event for unconfigured phone number",
                )
                continue

            for message in value.get("messages", []):
                if not isinstance(message, dict):
                    continue

                if message.get("type") != "text":
                    continue

                wa_id = str(message.get("from", ""))
                text_data = message.get("text", {})

                if not isinstance(text_data, dict):
                    continue

                message_text = str(
                    text_data.get("body", "")
                )

                if not is_registration_request(message_text):
                    logger.info(
                        "Verified non-registration WhatsApp message",
                    )
                    continue

                message_id = str(message.get("id", "")).strip()

                if not message_id:
                    logger.warning("WhatsApp message missing ID")
                    continue

                if not launch_enabled:
                    logger.info(
                        "Registration intent detected (dry-run only)"
                    )
                    continue

                async with AsyncSessionFactory() as inbox_session:
                    first_delivery = await whatsapp_inbox_repository.claim_message(
                        inbox_session,
                        message_id=message_id,
                        phone_number_id=phone_number_id,
                        wa_id=wa_id,
                        content=message_text,
                    )

                if not first_delivery:
                    logger.info("Duplicate WhatsApp message ignored")
                    continue

                logger.info("WhatsApp registration intent identified")

                try:
                    await process_registration_request(
                        phone_number_id=phone_number_id,
                        wa_id=wa_id,
                    )

                    async with AsyncSessionFactory() as inbox_session:
                        await whatsapp_inbox_repository.mark_succeeded(
                            inbox_session,
                            message_id=message_id,
                        )

                except Exception:
                    logger.exception("WhatsApp registration Flow failed")

                    async with AsyncSessionFactory() as inbox_session:
                        await whatsapp_inbox_repository.mark_failed(
                            inbox_session,
                            message_id=message_id,
                        )

    return {"status": "received"}
