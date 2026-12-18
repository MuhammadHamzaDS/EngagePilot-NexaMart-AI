import hmac
import hashlib
import secrets
import smtplib

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import caches

# Shared Redis cache for WhatsApp OTP request limits.
cache = caches["whatsapp_rate_limit"]
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.utils import timezone

from apps.engagepilot_integration.models import (
    WhatsAppCustomerLink,
    WhatsAppEmailChallenge,
)


OTP_TTL = timedelta(minutes=5)
User = get_user_model()


def _digest(*parts):
    value = "|".join(str(p) for p in parts).encode("utf-8")

    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        value,
        hashlib.sha256,
    ).hexdigest()


def start_flow_registration(*, session, full_name, email, city):
    """Start email OTP verification for a trusted Flow session."""

    if session is None:
        return {"ok": False, "message": "Invalid Flow session."}

    name = str(full_name or "").strip()
    city = str(city or "").strip()
    email = str(email or "").strip().lower()

    if not 2 <= len(name) <= 150:
        return {"ok": False, "message": "Enter a valid full name."}

    if not 2 <= len(city) <= 100:
        return {"ok": False, "message": "Enter a valid city."}

    if len(email) > 254:
        return {"ok": False, "message": "Enter a valid email."}

    try:
        validate_email(email)
    except ValidationError:
        return {"ok": False, "message": "Enter a valid email."}

    phone_id = session.phone_number_id
    wa_id = session.wa_id

    if WhatsAppCustomerLink.objects.filter(
        phone_number_id=phone_id,
        wa_id=wa_id,
    ).exists():
        return {
            "ok": False,
            "message": "This WhatsApp number is already linked.",
        }

    if User.objects.filter(email__iexact=email).exists():
        return {
            "ok": False,
            "message": "Email already registered. Use account linking.",
        }

    old = WhatsAppEmailChallenge.objects.filter(
        phone_number_id=phone_id,
        wa_id=wa_id,
    ).first()

    if old and old.created_at > timezone.now() - timedelta(seconds=60):
        return {
            "ok": False,
            "message": "Please wait before requesting another code.",
        }

    # Atomic cooldown lock shared across all Django workers.
    # The key identifies a WhatsApp sender without storing its ID.
    lock_key = "epwa-flow-cooldown-" + _digest(
        phone_id,
        wa_id,
    )

    try:
        acquired = cache.add(
            lock_key,
            "active",
            timeout=60,
        )
    except Exception:
        return {
            "ok": False,
            "message": "Verification temporarily unavailable.",
        }

    if not acquired:
        return {
            "ok": False,
            "message": "Please wait before requesting another code.",
        }

    hourly_key = "epwa-flow-otp-" + _digest(
        phone_id,
        wa_id,
        email,
        timezone.now().strftime("%Y%m%d%H"),
    )

    # Atomic cache.add requires a shared cache backend in production.
    try:
        cache.add(hourly_key, 0, timeout=3700)
        count = cache.incr(hourly_key)
    except Exception:
        return {
            "ok": False,
            "message": "Verification temporarily unavailable.",
        }

    if count > 5:
        return {
            "ok": False,
            "message": "Too many code requests. Try later.",
        }

    code = f"{secrets.randbelow(1000000):06d}"

    challenge, _ = WhatsAppEmailChallenge.objects.update_or_create(
        phone_number_id=phone_id,
        wa_id=wa_id,
        defaults={
            "flow_session": session,
            "mode": "REGISTER",
            "full_name": name,
            "city": city,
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
        "REGISTER",
        code,
    )
    challenge.save(update_fields=["otp_digest"])

    try:
        sent = send_mail(
            "NexaMart email verification",
            (
                f"Your NexaMart verification code is: {code}\n"
                "It expires in 5 minutes.\n"
                "Do not share this code with anyone."
            ),
            settings.DEFAULT_FROM_EMAIL,
            [email],
            fail_silently=False,
        )

        if sent != 1:
            raise OSError("Email was not accepted.")

    except (OSError, smtplib.SMTPException, ValueError):
        challenge.delete()
        return {
            "ok": False,
            "message": "Email delivery unavailable. Please try again.",
        }

    return {
        "ok": True,
        "message": "Verification code sent.",
        "expires_in_seconds": 300,
    }



def verify_flow_email_otp(*, session, code):
    """Verify a WhatsApp registration email challenge."""

    from django.db import transaction

    if session is None:
        return {
            "ok": False,
            "message": "Invalid registration session.",
        }

    if (
        not isinstance(code, str)
        or len(code) != 6
        or not code.isascii()
        or not code.isdecimal()
    ):
        return {
            "ok": False,
            "message": "Enter a valid 6-digit code.",
        }

    with transaction.atomic():
        challenge = (
            WhatsAppEmailChallenge.objects
            .select_for_update()
            .filter(
                phone_number_id=session.phone_number_id,
                wa_id=session.wa_id,
                mode="REGISTER",
                flow_session=session,
            )
            .first()
        )

        if challenge is None:
            return {
                "ok": False,
                "message": "Registration not found. Start again.",
            }

        if challenge.verified_at is not None:
            return {
                "ok": False,
                "message": "Email already verified.",
            }

        if challenge.expires_at <= timezone.now():
            return {
                "ok": False,
                "message": "Verification code expired.",
            }

        if challenge.attempts >= 5:
            return {
                "ok": False,
                "message": "Too many attempts. Request a new code.",
            }

        challenge.attempts += 1
        challenge.save(update_fields=["attempts"])

        expected = _digest(
            challenge.pk,
            challenge.email,
            challenge.mode,
            code,
        )

        if not hmac.compare_digest(
            challenge.otp_digest,
            expected,
        ):
            return {
                "ok": False,
                "message": "Incorrect verification code.",
            }

        challenge.verified_at = timezone.now()
        challenge.save(update_fields=["verified_at"])

    return {
        "ok": True,
        "message": "Email verified successfully.",
    }



def complete_flow_registration(
    *,
    flow_token,
    password,
    confirm_password,
):
    """Create verified customer and link WhatsApp atomically."""

    from django.contrib.auth import password_validation
    from django.db import IntegrityError, transaction

    from apps.account_security.models import AccountSecurityProfile
    from apps.whatsapp_flows.flow_sessions import token_digest
    from apps.whatsapp_flows.models import WhatsAppFlowSession

    if (
        not isinstance(flow_token, str)
        or not 32 <= len(flow_token) <= 128
    ):
        return {
            "ok": False,
            "message": "Invalid registration session.",
        }

    if (
        not isinstance(password, str)
        or not isinstance(confirm_password, str)
        or not 12 <= len(password) <= 256
        or password != confirm_password
    ):
        return {
            "ok": False,
            "message": "Invalid password or passwords do not match.",
        }

    try:
        with transaction.atomic():
            session = (
                WhatsAppFlowSession.objects
                .select_for_update()
                .filter(
                    token_digest=token_digest(flow_token),
                    expires_at__gt=timezone.now(),
                    is_used=False,
                )
                .first()
            )

            if session is None:
                return {
                    "ok": False,
                    "message": "Registration session expired or used.",
                }

            challenge = (
                WhatsAppEmailChallenge.objects
                .select_for_update()
                .filter(
                    flow_session=session,
                    phone_number_id=session.phone_number_id,
                    wa_id=session.wa_id,
                    mode="REGISTER",
                    verified_at__isnull=False,
                )
                .first()
            )

            if challenge is None:
                return {
                    "ok": False,
                    "message": "Please verify your email first.",
                }

            if User.objects.filter(
                email__iexact=challenge.email,
            ).exists():
                return {
                    "ok": False,
                    "message": "Email already registered.",
                }

            if WhatsAppCustomerLink.objects.filter(
                phone_number_id=session.phone_number_id,
                wa_id=session.wa_id,
            ).exists():
                return {
                    "ok": False,
                    "message": "WhatsApp number already linked.",
                }

            customer = User(
                username="wa_" + secrets.token_hex(12),
                email=challenge.email,
                role=User.Role.CUSTOMER,
                is_active=True,
            )

            try:
                password_validation.validate_password(
                    password,
                    user=customer,
                )
            except ValidationError as error:
                return {
                    "ok": False,
                    "message": " ".join(error.messages),
                }

            words = challenge.full_name.split(maxsplit=1)

            customer.first_name = words[0][:150]
            customer.last_name = (
                words[1][:150] if len(words) > 1 else ""
            )

            customer.phone_number = (
                "+" + session.wa_id
                if len(session.wa_id) <= 19
                else ""
            )

            customer.set_password(password)
            customer.save()

            from apps.engagepilot_integration.models import CustomerProfile

            CustomerProfile.objects.create(
                user=customer,
                city=challenge.city,
            )

            profile, _ = (
                AccountSecurityProfile.objects
                .get_or_create(user=customer)
            )

            profile.mark_email_verified()

            WhatsAppCustomerLink.objects.create(
                phone_number_id=session.phone_number_id,
                wa_id=session.wa_id,
                customer=customer,
            )

            session.is_used = True
            session.save(update_fields=["is_used"])

            challenge.delete()

    except IntegrityError:
        return {
            "ok": False,
            "message": "Account details already in use.",
        }

    return {
        "ok": True,
        "message": "Account created successfully.",
    }
