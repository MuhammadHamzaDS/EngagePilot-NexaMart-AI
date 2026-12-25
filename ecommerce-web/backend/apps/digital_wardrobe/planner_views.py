
from datetime import date

from django.shortcuts import get_object_or_404

from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from rest_framework.pagination import PageNumberPagination

from .image_views import WardrobeCustomerPermission

from .models import (
    SavedOutfit,
    OutfitPlan,
    WearHistory,
)

from .planner import (
    save_outfit,
    schedule_outfit,
    weekly_calendar,
    mark_outfit_worn,
)


class PlannerThrottle(UserRateThrottle):

    scope = "wardrobe_planner"
    rate = "90/minute"


class PlannerPagination(PageNumberPagination):

    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 100


class PlannerBase(APIView):

    permission_classes = [
        IsAuthenticated,
        WardrobeCustomerPermission,
    ]

    throttle_classes = [
        PlannerThrottle,
    ]

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):

        response = super().finalize_response(
            request,
            response,
            *args,
            **kwargs,
        )

        response["Cache-Control"] = (
            "private, no-store"
        )

        return response


class SaveOutfitSerializer(serializers.Serializer):

    name = serializers.CharField(
        max_length=150
    )

    item_ids = serializers.ListField(
        child=serializers.IntegerField(
            min_value=1,
            max_value=9223372036854775807,
        ),
        min_length=2,
        max_length=12,
    )

    occasion = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=60,
    )

    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
    )

    is_favorite = serializers.BooleanField(
        default=False
    )


class PlanSerializer(serializers.Serializer):

    outfit_id = serializers.IntegerField(
        min_value=1,
        max_value=9223372036854775807,
    )

    date = serializers.DateField()

    occasion = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=60,
    )

    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=500,
    )


class WornSerializer(serializers.Serializer):

    worn_on = serializers.DateField(
        required=False,
    )

    occasion = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=60,
    )

    mark_laundry = serializers.BooleanField(
        default=True
    )


class OutfitEditSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = SavedOutfit

        fields = [
            "name",
            "occasion",
            "notes",
            "is_favorite",
        ]


def outfit_data(outfit):

    entries = [
        entry
        for entry in outfit.outfit_items.all()
        if entry.item.owner_id == outfit.owner_id
    ]

    items = [
        entry.item
        for entry in entries
    ]

    return {
        "id": outfit.pk,
        "name": outfit.name,
        "occasion": outfit.occasion,
        "notes": outfit.notes,
        "is_favorite": outfit.is_favorite,
        "created_at": outfit.created_at,
        "item_count": len(items),

        "available_now": (
            len(items) >= 2
            and all(
                item.available_for_outfit
                for item in items
            )
        ),

        "items": [
            {
                "id": item.pk,
                "name": item.name,
                "category": item.category,
                "color_name": item.color_name,
                "color_hex": item.color_hex,
                "laundry_status": item.laundry_status,
                "is_archived": item.is_archived,
                "has_image": bool(item.image),
                "image_endpoint": (
                    f"/digital-wardrobe/items/"
                    f"{item.pk}/image/"
                    if item.image
                    else None
                ),
            }
            for item in items
        ],
    }


class SavedOutfitListView(PlannerBase):

    def get(self, request):

        queryset = (
            SavedOutfit.objects
            .filter(owner=request.user)
            .prefetch_related(
                "outfit_items__item"
            )
            .order_by("-created_at", "-id")
        )

        if request.query_params.get(
            "favorite"
        ) == "true":

            queryset = queryset.filter(
                is_favorite=True
            )

        paginator = PlannerPagination()

        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )

        return paginator.get_paginated_response(
            [
                outfit_data(outfit)
                for outfit in page
            ]
        )

    def post(self, request):

        serializer = SaveOutfitSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        outfit = save_outfit(
            owner=request.user,
            **serializer.validated_data,
        )

        return Response(
            outfit_data(outfit),
            status=201,
        )


class SavedOutfitDetailView(PlannerBase):

    def get_object(self, request, pk):

        return get_object_or_404(
            SavedOutfit.objects.filter(
                owner=request.user
            ).prefetch_related(
                "outfit_items__item"
            ),
            pk=pk,
        )

    def get(self, request, pk):

        return Response(
            outfit_data(
                self.get_object(request, pk)
            )
        )

    def patch(self, request, pk):

        outfit = self.get_object(request, pk)

        serializer = OutfitEditSerializer(
            instance=outfit,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(
            raise_exception=True
        )

        serializer.save()

        return Response(
            outfit_data(outfit)
        )

    def delete(self, request, pk):

        outfit = self.get_object(request, pk)

        outfit.delete()

        return Response(status=204)


class WeeklyPlannerView(PlannerBase):

    def get(self, request):

        selected = request.query_params.get(
            "date"
        )

        parsed = None

        if selected:

            try:

                parsed = date.fromisoformat(selected)

                if not 1900 <= parsed.year <= 9998:
                    raise ValueError

            except ValueError:

                raise serializers.ValidationError({
                    "date": "Use YYYY-MM-DD."
                })

        return Response(
            weekly_calendar(
                owner=request.user,
                date=parsed,
            )
        )

    def post(self, request):

        serializer = PlanSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        plan = schedule_outfit(
            owner=request.user,
            **serializer.validated_data,
        )

        return Response({
            "success": True,
            "id": plan.pk,
            "outfit_id": plan.outfit_id,
            "date": plan.date,
            "occasion": plan.occasion,
            "notes": plan.notes,
        }, status=201)


class PlanDetailView(PlannerBase):

    def delete(self, request, pk):

        plan = get_object_or_404(
            OutfitPlan,
            owner=request.user,
            pk=pk,
        )

        plan.delete()

        return Response(status=204)


class MarkWornView(PlannerBase):

    def post(self, request, pk):

        serializer = WornSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        return Response(
            mark_outfit_worn(
                owner=request.user,
                outfit_id=pk,
                **serializer.validated_data,
            )
        )


class WearHistoryView(PlannerBase):

    def get(self, request):

        queryset = (
            WearHistory.objects
            .filter(
                owner=request.user,
                item__owner=request.user,
            )
            .select_related(
                "item",
                "outfit",
            )
            .order_by(
                "-worn_on",
                "-id",
            )
        )

        paginator = PlannerPagination()

        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )

        return paginator.get_paginated_response([
            {
                "id": entry.pk,
                "item_id": entry.item_id,
                "item_name": entry.item.name,
                "category": entry.item.category,
                "worn_on": entry.worn_on,
                "occasion": entry.occasion,
                "outfit_name": (
                    entry.outfit.name
                    if (
                        entry.outfit
                        and entry.outfit.owner_id
                        == request.user.pk
                    )
                    else None
                ),
            }
            for entry in page
        ])
