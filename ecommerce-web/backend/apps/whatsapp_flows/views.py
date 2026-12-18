from .rate_limit import check_flow_rate_limit
from cryptography.exceptions import InvalidTag

import json
import logging

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .flow_crypto import (
    decrypt_flow_request,
    encrypt_flow_response,
)
from .flow_sessions import get_valid_flow_session
from .registration_service import (
    start_flow_registration,
    verify_flow_email_otp,
    complete_flow_registration,
)


logger = logging.getLogger(__name__)


@csrf_exempt
@require_POST
def whatsapp_flow_endpoint(request):
    allowed, rate_status = check_flow_rate_limit()

    if not allowed:
        return HttpResponse(status=rate_status)

    if len(request.body) > 65536:
        return HttpResponse(status=413)

    try:
        encrypted_payload = json.loads(
            request.body.decode("utf-8")
        )

        flow_data, aes_key, iv = decrypt_flow_request(
            encrypted_payload
        )

    except (ValueError, TypeError, KeyError, InvalidTag):
        return JsonResponse(
            {"error": "Invalid encrypted request"},
            status=400,
        )

    action = flow_data.get("action")

    if action == "ping":
        response = {
            "data": {"status": "active"}
        }

    else:
        token = flow_data.get("flow_token")
        session = get_valid_flow_session(token)

        if session is None:
            response = {
                "error_message": (
                    "Registration session expired. "
                    "Please request a new form."
                )
            }

        elif action == "INIT":
            response = {
                "screen": "ACCOUNT_SETUP",
                "data": {}
            }

        elif action == "data_exchange":
            data = flow_data.get("data", {})

            if not isinstance(data, dict):
                data = {}

            step = data.get("step")

            if step == "START_REGISTRATION":
                result = start_flow_registration(
                    session=session,
                    full_name=data.get("full_name"),
                    email=data.get("email"),
                    city=data.get("city"),
                )

                if result["ok"]:
                    response = {
                        "screen": "EMAIL_OTP",
                        "data": {}
                    }
                else:
                    response = {
                        "screen": "ACCOUNT_SETUP",
                        "data": {},
                        "error_message": result["message"],
                    }

            elif step == "VERIFY_EMAIL":
                result = verify_flow_email_otp(
                    session=session,
                    code=data.get("otp"),
                )

                if result["ok"]:
                    response = {
                        "screen": "PASSWORD_SETUP",
                        "data": {},
                    }
                else:
                    response = {
                        "screen": "EMAIL_OTP",
                        "data": {},
                        "error_message": result["message"],
                    }

            elif step == "COMPLETE_REGISTRATION":
                result = complete_flow_registration(
                    flow_token=token,
                    password=data.get("password"),
                    confirm_password=data.get("confirm_password"),
                )

                if result["ok"]:
                    response = {
                        "screen": "ACCOUNT_SUCCESS",
                        "data": {},
                    }
                else:
                    response = {
                        "screen": "PASSWORD_SETUP",
                        "data": {},
                        "error_message": result["message"],
                    }

            else:
                response = {
                    "error_message": (
                        "Unsupported registration step."
                    )
                }

        else:
            response = {
                "error_message": "Unsupported Flow action."
            }

    encrypted_response = encrypt_flow_response(
        response,
        aes_key,
        iv,
    )

    return HttpResponse(
        encrypted_response,
        content_type="text/plain",
        status=200,
    )
