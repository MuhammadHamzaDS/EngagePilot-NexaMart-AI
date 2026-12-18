
from django.conf import settings
from django.db.models import F
from django.utils import timezone
from rest_framework.response import Response

from .models import WhatsAppTicketNotification
from .views import EngagePilotAPIView
from .whatsapp_views import valid_phone_id


class TicketNoticeBase(EngagePilotAPIView):

    def scoped(self, request):
        phone = str(request.data.get("phone_number_id", ""))
        expected = str(
            getattr(settings, "NEXAMART_WHATSAPP_PHONE_ID", "")
        )

        if (
            not expected
            or phone != expected
            or not valid_phone_id(request)
        ):
            return None

        return WhatsAppTicketNotification.objects.filter(
            link__phone_number_id=phone,
            link__notifications_opt_in=True,
            link__customer__is_active=True,
            link__customer_id=F("ticket__customer_id"),
        )

    def event(self, request):
        raw = str(request.data.get("event_id", ""))
        if not raw.isdecimal() or len(raw) > 18:
            return None
        return self.scoped(request).select_related(
            "ticket", "link"
        ).filter(pk=int(raw)).first()


class TicketNoticePending(TicketNoticeBase):

    def post(self, request):
        q = self.scoped(request)
        if q is None:
            return Response({"detail": "Forbidden"}, status=403)

        ids = list(
            q.filter(
                status=WhatsAppTicketNotification.Status.PENDING
            )
            .order_by("created_at", "pk")
            .values_list("pk", flat=True)[:100]
        )

        return Response({"events": ids})


class TicketNoticeEvent(TicketNoticeBase):

    def post(self, request):
        q = self.scoped(request)
        if q is None:
            return Response({"detail": "Forbidden"}, status=403)

        event = self.event(request)
        if event is None:
            return Response({"eligible": False}, status=404)

        if event.status not in (
            WhatsAppTicketNotification.Status.PENDING,
            WhatsAppTicketNotification.Status.QUEUED,
        ):
            return Response({"eligible": False})

        # Never send an outdated complaint status.
        if event.ticket.status != event.new_status:
            return Response({"eligible": False})

        return Response({
            "eligible": True,
            "to": event.link.wa_id,
            "ticket_number": event.ticket.ticket_number,
            "update": event.new_status.replace("_", " ").title(),
        })


class TicketNoticeAck(TicketNoticeBase):

    def post(self, request):
        q = self.scoped(request)
        if q is None:
            return Response({"detail": "Forbidden"}, status=403)

        event = self.event(request)
        if event is None:
            return Response({"accepted": False}, status=404)

        q.filter(
            pk=event.pk,
            status=WhatsAppTicketNotification.Status.PENDING,
        ).update(
            status=WhatsAppTicketNotification.Status.QUEUED,
        )

        return Response({"accepted": True})


# NEXAMART_TICKET_DELIVERY_RESULT_V1
class TicketNoticeResult(TicketNoticeBase):
    """Authenticated result reporting from the V3 WhatsApp worker."""

    def post(self, request):
        from django.db import transaction
        from django.utils import timezone

        q = self.scoped(request)
        if q is None:
            return Response({"detail": "Forbidden"}, status=403)

        raw = str(request.data.get("event_id", ""))
        if not raw.isdecimal() or len(raw) > 18:
            return Response(
                {"detail": "Invalid event ID"},
                status=400,
            )

        outcome = str(
            request.data.get("outcome", "")
        ).strip().lower()

        if outcome not in ("sent", "failed", "uncertain"):
            return Response(
                {"detail": "Invalid outcome"},
                status=400,
            )

        provider_id = str(
            request.data.get("provider_message_id") or ""
        ).strip()

        if len(provider_id) > 255:
            return Response(
                {"detail": "Provider ID too long"},
                status=400,
            )

        # Store only a short non-sensitive error code.
        allowed_errors = {
            "",
            "delivery_uncertain",
            "permanent_failure",
            "retry_exhausted",
        }

        error_code = str(
            request.data.get("error_code") or ""
        ).strip()

        if error_code not in allowed_errors:
            return Response(
                {"detail": "Invalid error code"},
                status=400,
            )

        if outcome == "sent" and not provider_id:
            return Response(
                {"detail": "Provider message ID required"},
                status=400,
            )

        with transaction.atomic():
            event = (
                q.select_for_update()
                .filter(pk=int(raw))
                .first()
            )

            if event is None:
                return Response(
                    {"detail": "Event not found"},
                    status=404,
                )

            # Finalized notifications cannot be downgraded.
            if event.status in (
                WhatsAppTicketNotification.Status.SENT,
                WhatsAppTicketNotification.Status.FAILED,
            ):
                return Response({
                    "accepted": True,
                    "status": event.status,
                    "already_final": True,
                })

            if event.status != WhatsAppTicketNotification.Status.QUEUED:
                return Response(
                    {"detail": "Event not queued"},
                    status=409,
                )

            if outcome == "sent":
                event.status = (
                    WhatsAppTicketNotification.Status.SENT
                )
                event.provider_message_id = provider_id
                event.last_error = ""
                event.sent_at = timezone.now()

            elif outcome == "failed":
                event.status = (
                    WhatsAppTicketNotification.Status.FAILED
                )
                event.last_error = (
                    error_code or "permanent_failure"
                )

            else:
                # Keep the event queued, but flag it for review.
                event.last_error = "delivery_uncertain"

            event.attempts += 1

            event.save(update_fields=[
                "status",
                "provider_message_id",
                "last_error",
                "sent_at",
                "attempts",
            ])

            return Response({
                "accepted": True,
                "status": event.status,
            })
