import os
import re
from urllib.parse import quote

import httpx


async def send_registration_flow(
    *,
    wa_id: str,
    flow_token: str,
) -> dict:
    """Send NexaMart account setup Flow using Meta Cloud API."""

    access_token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    flow_id = os.getenv("WHATSAPP_FLOW_ID", "").strip()

    if not all((access_token, phone_id, flow_id)):
        raise RuntimeError("WhatsApp configuration missing.")

    if not re.fullmatch(r"[0-9]{7,32}", wa_id):
        raise ValueError("Invalid customer WhatsApp ID.")

    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", flow_token):
        raise ValueError("Invalid Flow token.")

    if not phone_id.isdecimal() or not flow_id.isdecimal():
        raise ValueError("Invalid Meta configuration.")

    url = (
        "https://graph.facebook.com/v23.0/"
        + quote(phone_id)
        + "/messages"
    )

    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": wa_id,
        "type": "interactive",
        "interactive": {
            "type": "flow",
            "header": {
                "type": "text",
                "text": "NexaMart Account"
            },
            "body": {
                "text": "Create your NexaMart account securely."
            },
            "footer": {
                "text": "NexaMart Customer Support"
            },
            "action": {
                "name": "flow",
                "parameters": {
                    "flow_message_version": "3",
                    "flow_action": "navigate",
                    "flow_token": flow_token,
                    "flow_id": flow_id,
                    "flow_cta": "Create Account",
                    "flow_action_payload": {
                        "screen": "ACCOUNT_SETUP"
                    }
                }
            }
        }
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=payload,
        )

    response.raise_for_status()

    return {
        "status": "sent",
        "http_status": response.status_code,
    }
