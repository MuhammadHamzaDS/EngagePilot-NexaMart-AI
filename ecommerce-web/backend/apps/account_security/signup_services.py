
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from .models import AccountSecurityProfile
from .signup_models import EmailSignupChallenge


logger = logging.getLogger(__name__)
User = get_user_model()

OTP_EXPIRY_MINUTES = 5
MAX_OTP_ATTEMPTS = 5
RESEND_COOLDOWN_SECONDS = 60


def hash_otp(challenge_id, email, code):
    message = f"{challenge_id}:{email}:{code}"

    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def start_email_signup(validated_data):
    email = validated_data["email"].strip().lower()
    username = validated_data["username"].strip()

    if User.objects.filter(email__iexact=email).exists():
        raise serializers.ValidationError({
            "email": "This email is already registered."
        })

    if User.objects.filter(username__iexact=username).exists():
        raise serializers.ValidationError({
            "username": "This username is already taken."
        })

    temporary_user = User(username=username, email=email)
    temporary_user.set_password(validated_data["password"])

    code = f"{secrets.randbelow(1000000):06d}"

    # A PostgreSQL advisory lock serializes requests for this email.
    lock_key = int.from_bytes(
        hashlib.sha256(email.encode("utf-8")).digest()[:8],
        byteorder="big",
        signed=True,
    )

    from django.db import connection

    with transaction.atomic():
        if connection.vendor != "postgresql":
            raise RuntimeError(
                "Email signup locking requires PostgreSQL."
            )

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                [lock_key],
            )

        now = timezone.now()

        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError({
                "email": "This email is already registered."
            })

        if User.objects.filter(
            username__iexact=username
        ).exists():
            raise serializers.ValidationError({
                "username": "This username is already taken."
            })

        challenge = (
            EmailSignupChallenge.objects
            .select_for_update()
            .filter(email=email)
            .first()
        )

        if challenge is not None:
            elapsed = (
                now - challenge.created_at
            ).total_seconds()

            if elapsed < RESEND_COOLDOWN_SECONDS:
                raise serializers.ValidationError({
                    "email": (
                        "Please wait 60 seconds before "
                        "requesting another OTP."
                    )
                })

        if challenge is None:
            challenge = EmailSignupChallenge(email=email)

        challenge.username = username
        challenge.first_name = validated_data.get(
            "first_name", ""
        )
        challenge.last_name = validated_data.get(
            "last_name", ""
        )
        challenge.phone_number = validated_data.get(
            "phone_number", ""
        )
        challenge.password_hash = temporary_user.password
        challenge.expires_at = now + timedelta(
            minutes=OTP_EXPIRY_MINUTES
        )
        challenge.attempts = 0
        challenge.created_at = now

        # Save first so the challenge has a database ID.
        challenge.otp_digest = "pending"
        challenge.save()

        challenge.otp_digest = hash_otp(
            challenge.pk, email, code
        )
        challenge.save(update_fields=["otp_digest"])

        # If SMTP fails, the database transaction rolls back.
        try:
            sent = send_mail(
                subject="NexaMart - Verify Your Email",
                message=(
                    f"Your NexaMart verification code is: "
                    f"{code}\n\n"
                    "This code expires in 5 minutes.\n"
                    "Do not share this code with anyone."
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )

            if sent != 1:
                raise RuntimeError(
                    "SMTP did not accept the email."
                )

        except Exception:
            logger.exception(
                "NexaMart signup verification email failed"
            )
            raise serializers.ValidationError({
                "email": (
                    "Email delivery failed. "
                    "Please try again."
                )
            })

    return {
        "message": "Verification OTP sent to your email.",
        "email": email,
        "expires_in_seconds": 300,
    }


def verify_email_signup(email, code):
    email = email.strip().lower()
    code = str(code).strip()

    if (
        len(code) != 6
        or not code.isascii()
        or not code.isdecimal()
    ):
        raise serializers.ValidationError({
            "code": "Enter a valid 6-digit OTP."
        })

    with transaction.atomic():
        challenge = (
            EmailSignupChallenge.objects
            .select_for_update()
            .filter(email=email)
            .first()
        )

        if challenge is None:
            raise serializers.ValidationError({
                "code": (
                    "Invalid or expired verification request."
                )
            })

        error = None

        if challenge.expires_at <= timezone.now():
            challenge.delete()
            error = "OTP expired. Please register again."

        elif challenge.attempts >= MAX_OTP_ATTEMPTS:
            challenge.delete()
            error = (
                "Too many attempts. Please register again."
            )

        else:
            expected_digest = hash_otp(
                challenge.pk, email, code
            )

            if not hmac.compare_digest(
                challenge.otp_digest,
                expected_digest,
            ):
                challenge.attempts += 1

                if challenge.attempts >= MAX_OTP_ATTEMPTS:
                    challenge.delete()
                    error = (
                        "Too many attempts. "
                        "Please register again."
                    )
                else:
                    challenge.save(
                        update_fields=["attempts"]
                    )
                    error = "Incorrect verification code."

        if error is None:
            if User.objects.filter(
                email__iexact=email
            ).exists():
                raise serializers.ValidationError({
                    "email": "Email already registered."
                })

            if User.objects.filter(
                username__iexact=challenge.username
            ).exists():
                raise serializers.ValidationError({
                    "username": "Username already taken."
                })

            user = User(
                username=challenge.username,
                email=challenge.email,
                first_name=challenge.first_name,
                last_name=challenge.last_name,
                phone_number=challenge.phone_number,
                role=User.Role.CUSTOMER,
                is_active=True,
            )

            # Password is already hashed by Django.
            user.password = challenge.password_hash

            try:
                with transaction.atomic():
                    user.save()

                    profile, _ = (
                        AccountSecurityProfile.objects
                        .get_or_create(user=user)
                    )
                    profile.mark_email_verified()

                    challenge.delete()

            except IntegrityError:
                raise serializers.ValidationError({
                    "email": (
                        "Account details are already in use."
                    )
                })

    # Raise outside the transaction so failed attempts persist.
    if error is not None:
        raise serializers.ValidationError({
            "code": error
        })

    return user
