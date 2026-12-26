import os
import json

from datetime import timedelta
from decimal import Decimal
from urllib.request import Request, urlopen

from django.db.models import Count

from rest_framework import serializers
from rest_framework.permissions import (
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    TryOnDailyUsage,
    TryOnEvent,
    TryOnPolicy,
)

from .quota import today, policy


class AdminOnly(BasePermission):

    def has_permission(self, request, view):
        return (
            request.user.is_active
            and getattr(
                request.user,
                "role",
                "",
            ) == "ADMIN"
        )


class Controls(serializers.Serializer):

    enabled = serializers.BooleanField()

    site_limit = serializers.IntegerField(
        min_value=0,
        max_value=10000,
    )

    user_limit = serializers.IntegerField(
        min_value=0,
        max_value=10000,
    )

    low_balance = serializers.IntegerField(
        min_value=0,
        max_value=1000000,
    )


def balance():

    key = os.getenv(
        "FASHN_API_KEY",
        "",
    ).strip()

    if not key:
        return None

    try:
        req = Request(
            "https://api.fashn.ai/v1/credits",
            headers={
                "Authorization": "Bearer " + key
            },
        )

        with urlopen(
            req,
            timeout=6,
        ) as response:

            total = json.loads(
                response.read(65536)
            )["credits"]["total"]

        return (
            total
            if type(total) is int and total >= 0
            else None
        )

    except Exception:
        return None


class Monitor(APIView):

    permission_classes = [
        IsAuthenticated,
        AdminOnly,
    ]

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        r = super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

        r["Cache-Control"] = "private, no-store"

        return r

    def get(self, request):

        p = policy()
        credits = balance()
        day = today()

        rows = TryOnDailyUsage.objects.filter(
            day=day
        )

        events = TryOnEvent.objects.filter(
            day__range=(
                day - timedelta(days=29),
                day,
            )
        )

        series = list(
            events.values(
                "day",
                "outcome",
            ).annotate(
                count=Count("pk")
            ).order_by(
                "day",
                "outcome",
            )
        )

        count = sum(
            x["count"]
            for x in series
            if x["outcome"] == "completed"
        )

        customers = rows.filter(
            scope__startswith="user:",
            used__gt=0,
        )

        return Response({

            "settings": Controls(p).data,

            "day": day,

            "credits": credits,

            "low": (
                None
                if credits is None
                else credits <= p.low_balance
            ),

            "used_today": (
                rows.filter(
                    scope="site"
                ).values_list(
                    "used",
                    flat=True,
                ).first() or 0
            ),

            "customer_count": customers.count(),

            "customers": list(
                customers.order_by(
                    "-used",
                    "scope",
                ).values(
                    "scope",
                    "used",
                )[:100]
            ),

            "series": series,

            "estimated_usd_30d": str(
                Decimal("0.075") * count
            ),

            "recent": list(
                events.order_by(
                    "-pk"
                ).values(
                    "customer",
                    "outcome",
                    "created",
                )[:50]
            ),
        })

    def patch(self, request):

        data = Controls(
            data=request.data
        )

        data.is_valid(
            raise_exception=True
        )

        p, _ = TryOnPolicy.objects.update_or_create(
            pk=1,
            defaults=data.validated_data,
        )

        return Response(
            Controls(p).data
        )
