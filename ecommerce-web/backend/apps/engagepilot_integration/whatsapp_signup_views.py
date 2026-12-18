
"""Email OTP registration and website-account linking via WhatsApp.

OTP is delivered by email. Website passwords are entered only on
the first-party password setup page, never inside WhatsApp chat.
"""

import hashlib
import hmac
import secrets
import smtplib
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import password_validation
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone

from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.account_security.models import AccountSecurityProfile

from .models import WhatsAppCustomerLink, WhatsAppEmailChallenge
from .views import EngagePilotAPIView
from .whatsapp_views import valid_phone_id


OTP_TTL = timedelta(minutes=5)
PASSWORD_TTL = timedelta(minutes=15)
MAX_ATTEMPTS = 5


def _digest(*parts):
    data = "|".join(str(part) for part in parts).encode("utf8")
    return hmac.new(
        settings.SECRET_KEY.encode("utf8"),
        data,
        hashlib.sha256,
    ).hexdigest()


def _sender(request):
    if not valid_phone_id(request):
        raise serializers.ValidationError({
            "sender": "Invalid service connection."
        })

    phone_id = str(request.data.get("phone_number_id", ""))
    wa_id = str(request.data.get("wa_id", ""))

    if (
        not phone_id.isdecimal()
        or not 1 <= len(phone_id) <= 64
        or not wa_id.isdecimal()
        or not 7 <= len(wa_id) <= 32
    ):
        raise serializers.ValidationError({
            "sender": "Invalid signed WhatsApp sender."
        })

    return phone_id, wa_id


def _email(raw):
    if not isinstance(raw, str) or len(raw) > 254:
        raise serializers.ValidationError({
            "email": "Valid email required."
        })

    value = raw.strip().lower()

    try:
        validate_email(value)
    except ValidationError:
        raise serializers.ValidationError({
            "email": "Valid email required."
        })

    return value


class WhatsAppSignupStart(EngagePilotAPIView):

    def post(self, request):
        phone_id, wa_id = _sender(request)

        email = _email(request.data.get("email"))
        mode = str(request.data.get("mode", "REGISTER")).upper()
        name = str(request.data.get("full_name") or "").strip()

        if (
            mode not in ("REGISTER", "LINK")
            or (mode == "REGISTER" and not 2 <= len(name) <= 150)
        ):
            raise serializers.ValidationError({
                "detail": "Select REGISTER/LINK and provide a valid name."
            })

        if WhatsAppCustomerLink.objects.filter(
            phone_number_id=phone_id,
            wa_id=wa_id,
        ).exists():
            return Response(
                {"detail": "This WhatsApp sender is already linked."},
                status=409,
            )

        exists = User.objects.filter(
            email__iexact=email
        ).exists()

        if mode == "REGISTER" and exists:
            return Response(
                {
                    "detail": (
                        "Email already registered. "
                        "Select existing-account linking."
                    )
                },
                status=409,
            )

        if mode == "LINK" and not User.objects.filter(
            email__iexact=email,
            is_active=True,
            role=User.Role.CUSTOMER,
        ).exists():
            return Response(
                {
                    "detail": (
                        "Could not start account linking. "
                        "Check details or contact support."
                    )
                },
                status=400,
            )

        old = WhatsAppEmailChallenge.objects.filter(
            phone_number_id=phone_id,
            wa_id=wa_id,
        ).first()

        if (
            old
            and old.created_at
            > timezone.now() - timedelta(seconds=60)
        ):
            return Response(
                {"detail": "Please wait before requesting another code."},
                status=429,
            )

        hourly_key = (
            "epwa-otp-hour-"
            + _digest(
                phone_id,
                wa_id,
                email,
                timezone.now().strftime("%Y%m%d%H"),
            )
        )

        count = cache.get(hourly_key, 0)

        if count >= 5:
            return Response(
                {
                    "detail": (
                        "Too many verification requests. Try later."
                    )
                },
                status=429,
            )

        cache.set(
            hourly_key,
            count + 1,
            timeout=3700,
        )

        code = f"{secrets.randbelow(1_000_000):06d}"

        challenge, _ = WhatsAppEmailChallenge.objects.update_or_create(
            phone_number_id=phone_id,
            wa_id=wa_id,
            defaults={
                "mode": mode,
                "full_name": name,
                "email": email,
                "otp_digest": "",
                "expires_at": timezone.now() + OTP_TTL,
                "attempts": 0,
                "created_at": timezone.now(),
                "verified_at": None,
                "setup_digest": "",
                "setup_expires_at": None,
            },
        )

        challenge.otp_digest = _digest(
            challenge.pk,
            email,
            mode,
            code,
        )

        challenge.save(update_fields=["otp_digest"])

        try:
            sent = send_mail(
                "NexaMart email verification",
                (
                    f"Your NexaMart verification code is: {code}\n"
                    "It expires in 5 minutes.\n"
                    "Do not share this code with anyone except "
                    "the signup conversation you initiated."
                ),
                settings.DEFAULT_FROM_EMAIL,
                [email],
                fail_silently=False,
            )

            if sent != 1:
                raise OSError(
                    "Email provider did not accept the verification message"
                )

        except (OSError, smtplib.SMTPException, ValueError):
            challenge.delete()

            return Response(
                {
                    "detail": (
                        "Email delivery is unavailable. Please try later."
                    )
                },
                status=503,
            )

        return Response({
            "status": "otp_sent",
            "expires_in_seconds": 300,
        })


class WhatsAppSignupVerify(EngagePilotAPIView):

    def post(self, request):
        phone_id, wa_id = _sender(request)
        code = str(request.data.get("code", "")).strip()

        if (
            len(code) != 6
            or not code.isascii()
            or not code.isdecimal()
        ):
            return Response(
                {"detail": "Enter the 6-digit email code."},
                status=400,
            )

        with transaction.atomic():
            challenge = (
                WhatsAppEmailChallenge.objects
                .select_for_update()
                .filter(
                    phone_number_id=phone_id,
                    wa_id=wa_id,
                )
                .first()
            )

            if (
                not challenge
                or challenge.verified_at
                or challenge.expires_at <= timezone.now()
                or challenge.attempts >= MAX_ATTEMPTS
            ):
                return Response(
                    {
                        "detail": (
                            "Code expired or too many attempts. "
                            "Start again."
                        )
                    },
                    status=400,
                )

            challenge.attempts += 1
            challenge.save(update_fields=["attempts"])

            correct = hmac.compare_digest(
                challenge.otp_digest,
                _digest(
                    challenge.pk,
                    challenge.email,
                    challenge.mode,
                    code,
                ),
            )

            if not correct:
                return Response(
                    {
                        "detail": (
                            "Incorrect code. Please check your email."
                        )
                    },
                    status=400,
                )

            # WhatsApp-only registration:
            # verified email -> passwordless customer -> shopping.
            if challenge.mode == "REGISTER":
                if User.objects.filter(
                    email__iexact=challenge.email
                ).exists():
                    return Response(
                        {"detail": "Email already registered. Use LOGIN."},
                        status=409,
                    )

                if WhatsAppCustomerLink.objects.filter(
                    phone_number_id=phone_id,
                    wa_id=wa_id,
                ).exists():
                    return Response(
                        {"detail": "WhatsApp number already linked."},
                        status=409,
                    )

                words = challenge.full_name.split(maxsplit=1)

                customer = User(
                    username="wa_" + secrets.token_hex(12),
                    email=challenge.email,
                    role=User.Role.CUSTOMER,
                    is_active=True,
                    first_name=words[0][:150] if words else "",
                    last_name=words[1][:150] if len(words) > 1 else "",
                )

                customer.phone_number = (
                    "+" + wa_id if len(wa_id) <= 19 else ""
                )

                # No website password for WhatsApp-only customers.
                customer.set_unusable_password()

                try:
                    with transaction.atomic():
                        customer.save()

                        profile, _ = (
                            AccountSecurityProfile.objects
                            .get_or_create(user=customer)
                        )
                        profile.mark_email_verified()

                        WhatsAppCustomerLink.objects.create(
                            phone_number_id=phone_id,
                            wa_id=wa_id,
                            customer=customer,
                        )

                        challenge.delete()

                except IntegrityError:
                    return Response(
                        {"detail": "Account already exists or is linked."},
                        status=409,
                    )

                return Response({
                    "status": "linked",
                    "linked": True,
                    "message": "Email verified. WhatsApp shopping enabled.",
                })

            if challenge.mode == "LINK":
                user = User.objects.filter(
                    email__iexact=challenge.email,
                    is_active=True,
                    role=User.Role.CUSTOMER,
                ).first()

                if not user:
                    return Response(
                        {
                            "detail": (
                                "Account unavailable. Contact support."
                            )
                        },
                        status=400,
                    )

                link = (
                    WhatsAppCustomerLink.objects
                    .select_for_update()
                    .filter(
                        phone_number_id=phone_id,
                        wa_id=wa_id,
                    )
                    .first()
                )

                if link and link.customer_id != user.pk:
                    return Response(
                        {
                            "detail": (
                                "WhatsApp already linked to another user."
                            )
                        },
                        status=409,
                    )

                WhatsAppCustomerLink.objects.get_or_create(
                    phone_number_id=phone_id,
                    wa_id=wa_id,
                    defaults={"customer": user},
                )

                challenge.delete()

                return Response({
                    "status": "linked",
                    "linked": True,
                })

            challenge.verified_at = timezone.now()

            setup_token = secrets.token_urlsafe(32)

            challenge.setup_digest = hashlib.sha256(
                setup_token.encode()
            ).hexdigest()

            challenge.setup_expires_at = (
                timezone.now() + PASSWORD_TTL
            )

            challenge.save(
                update_fields=[
                    "verified_at",
                    "setup_digest",
                    "setup_expires_at",
                ]
            )

        origin = str(
            getattr(
                settings,
                "NEXAMART_PUBLIC_PASSWORD_ORIGIN",
                "",
            )
        ).strip().rstrip("/")

        if not origin:
            origin = request.build_absolute_uri(
                "/api/integrations/engagepilot/"
                "whatsapp/password-setup/"
            )
        else:
            origin += (
                "/api/integrations/engagepilot/"
                "whatsapp/password-setup/"
            )

        if (
            not origin.startswith("https://")
            and not origin.startswith("http://127.0.0.1:")
            and not origin.startswith("http://localhost:")
        ):
            return Response(
                {
                    "detail": (
                        "Secure HTTPS password URL not configured."
                    )
                },
                status=503,
            )

        return Response({
            "status": "password_required",
            "password_setup_url": (
                origin + "#token=" + setup_token
            ),
            "expires_in_seconds": 900,
        })


PASSWORD_SETUP_HTML = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NexaMart Secure Password Setup</title>
<style>
body {
    font: 16px system-ui;
    background: #edf6f2;
    color: #132e26;
    display: grid;
    place-items: center;
    min-height: 90vh;
}
main {
    background: white;
    max-width: 400px;
    padding: 30px;
    border-radius: 16px;
    box-shadow: 0 8px 28px #1233;
    width: 90%;
}
input, button {
    width: 100%;
    box-sizing: border-box;
    padding: 12px;
    margin: 10px 0;
}
button {
    background: #087b5b;
    color: white;
    border: 0;
    border-radius: 8px;
    cursor: pointer;
}
p {
    line-height: 1.5;
}
</style>
</head>
<body>
<main>
<h2>NexaMart — Set website password</h2>
<p>
Your email has already been verified on WhatsApp.
Set a strong password here; never send it in chat.
</p>
<form id="f">
<label>
New password
<input id="p" type="password"
autocomplete="new-password" minlength="12" required>
</label>
<label>
Confirm password
<input id="c" type="password"
autocomplete="new-password" minlength="12" required>
</label>
<button type="submit">
Create my NexaMart account
</button>
</form>
<p id="result" role="status"></p>
</main>
<script>
const token = new URLSearchParams(
    location.hash.slice(1)
).get('token');

history.replaceState(null, '', location.pathname);

const f = document.getElementById('f');
const out = document.getElementById('result');

f.onsubmit = async e => {
    e.preventDefault();

    const p = document.getElementById('p').value;
    const c = document.getElementById('c').value;

    if (!token) {
        out.textContent =
            'Missing/expired setup link. Request a new email code in WhatsApp.';
        return;
    }

    if (p !== c) {
        out.textContent = 'Passwords do not match.';
        return;
    }

    out.textContent = 'Creating account...';

    try {
        const r = await fetch(
            '/api/integrations/engagepilot/whatsapp/signup/complete/',
            {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    token,
                    password: p
                })
            }
        );

        const d = await r.json();

        if (!r.ok) {
            out.textContent =
                typeof d.detail === 'string'
                    ? d.detail
                    : 'Could not create account. Try a new signup.';
            return;
        }

        out.textContent =
            'Account created. Return to WhatsApp and type DONE. ' +
            'You can also login to the NexaMart website ' +
            'using your email and new password.';

        f.reset();
        f.style.display = 'none';

    } catch (_) {
        out.textContent = 'Connection error. Try again.';
    }
};
</script>
</body>
</html>'''


class WhatsAppPasswordPage(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        response = HttpResponse(
            PASSWORD_SETUP_HTML,
            content_type="text/html; charset=utf-8",
        )

        response["Cache-Control"] = "no-store"
        response["Referrer-Policy"] = "no-referrer"
        response["Content-Security-Policy"] = (
            "default-src 'none'; "
            "script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; "
            "connect-src 'self'; "
            "form-action 'none'; "
            "base-uri 'none'"
        )

        return response


class WhatsAppSignupComplete(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        if (
            not request.is_secure()
            and request.get_host().split(":")[0]
            not in ("localhost", "127.0.0.1")
        ):
            return Response(
                {"detail": "HTTPS is required."},
                status=400,
            )

        token = request.data.get("token", "")
        password = request.data.get("password")

        if (
            not isinstance(token, str)
            or not 32 <= len(token) <= 100
            or not isinstance(password, str)
            or not 12 <= len(password) <= 256
        ):
            return Response(
                {"detail": "Invalid or expired setup request."},
                status=400,
            )

        digest = hashlib.sha256(
            token.encode()
        ).hexdigest()

        with transaction.atomic():
            challenge = (
                WhatsAppEmailChallenge.objects
                .select_for_update()
                .filter(
                    setup_digest=digest,
                    mode="REGISTER",
                    verified_at__isnull=False,
                    setup_expires_at__gt=timezone.now(),
                )
                .first()
            )

            if challenge is None:
                return Response(
                    {
                        "detail": (
                            "This setup link has expired "
                            "or already been used."
                        )
                    },
                    status=400,
                )

            if User.objects.filter(
                email__iexact=challenge.email
            ).exists():
                return Response(
                    {
                        "detail": (
                            "Email already registered. "
                            "Please link your existing account."
                        )
                    },
                    status=409,
                )

            if WhatsAppCustomerLink.objects.filter(
                phone_number_id=challenge.phone_number_id,
                wa_id=challenge.wa_id,
            ).exists():
                return Response(
                    {
                        "detail": (
                            "This WhatsApp number already "
                            "belongs to an account."
                        )
                    },
                    status=409,
                )

            candidate = User(
                username="wa_" + secrets.token_hex(12),
                email=challenge.email,
                role=User.Role.CUSTOMER,
                is_active=True,
            )

            try:
                password_validation.validate_password(
                    password,
                    user=candidate,
                )
            except ValidationError as error:
                return Response(
                    {
                        "detail": " ".join(error.messages)
                    },
                    status=400,
                )

            words = challenge.full_name.split(maxsplit=1)

            candidate.first_name = words[0][:150]

            candidate.last_name = (
                words[1][:150]
                if len(words) > 1
                else ""
            )

            candidate.phone_number = (
                "+" + challenge.wa_id
                if len(challenge.wa_id) <= 19
                else ""
            )

            candidate.set_password(password)

            try:
                # Keep user, verified profile, WhatsApp link
                # and challenge consumption atomic.
                with transaction.atomic():
                    candidate.save()

                    profile, _ = (
                        AccountSecurityProfile.objects
                        .get_or_create(user=candidate)
                    )

                    profile.mark_email_verified()

                    WhatsAppCustomerLink.objects.create(
                        phone_number_id=challenge.phone_number_id,
                        wa_id=challenge.wa_id,
                        customer=candidate,
                    )

                    challenge.delete()

            except IntegrityError:
                return Response(
                    {
                        "detail": (
                            "Account details are already in use. "
                            "Please contact support."
                        )
                    },
                    status=409,
                )

        return Response({
            "status": "created",
            "message": (
                "Account created. Return to WhatsApp "
                "and type DONE."
            ),
        })
