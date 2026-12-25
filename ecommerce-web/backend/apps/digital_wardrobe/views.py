
from decimal import Decimal

from django.db.models import (
    Count,
    Max,
    Sum,
    Q,
)

from rest_framework import (
    viewsets,
    serializers,
)

from rest_framework.decorators import action

from rest_framework.response import Response

from rest_framework.permissions import IsAuthenticated

from rest_framework.pagination import PageNumberPagination

from rest_framework.throttling import UserRateThrottle

from .models import (
    WardrobeItem,
    SavedOutfit,
    OutfitPlan,
    WearHistory,
)

from .image_views import WardrobeCustomerPermission

from .serializers import (
    WardrobeItemSerializer,
    FavoriteSerializer,
    ArchiveSerializer,
    LaundrySerializer,
)


class WardrobeThrottle(UserRateThrottle):

    scope = "wardrobe_management"
    rate = "120/minute"


class WardrobePagination(PageNumberPagination):

    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 100


def parse_boolean(value):

    value = str(value).strip().casefold()

    if value in ("true", "1"):
        return True

    if value in ("false", "0"):
        return False

    raise serializers.ValidationError(
        "Expected true or false."
    )


class WardrobeItemViewSet(viewsets.ModelViewSet):

    serializer_class = WardrobeItemSerializer

    permission_classes = [
        IsAuthenticated,
        WardrobeCustomerPermission,
    ]

    throttle_classes = [
        WardrobeThrottle,
    ]

    pagination_class = WardrobePagination

    filter_backends = []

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

    def get_queryset(self):

        if not self.request.user.is_authenticated:
            return WardrobeItem.objects.none()

        queryset = (
            WardrobeItem.objects
            .filter(
                owner=self.request.user
            )
            .annotate(
                wear_count=Count(
                    "wear_history",
                    distinct=True,
                ),
                last_worn=Max(
                    "wear_history__worn_on"
                ),
            )
            .order_by("-created_at", "-id")
        )

        if self.action != "list":
            return queryset

        params = self.request.query_params

        archived = params.get(
            "archived",
            "false",
        )

        queryset = queryset.filter(
            is_archived=parse_boolean(archived)
        )

        filters = {
            "category": WardrobeItem.Category.values,
            "season": WardrobeItem.Season.values,
            "clothing_type": WardrobeItem.ClothingType.values,
            "laundry_status": WardrobeItem.LaundryStatus.values,
            "condition": WardrobeItem.Condition.values,
        }

        for field, choices in filters.items():

            value = params.get(field)

            if not value:
                continue

            if value not in choices:

                raise serializers.ValidationError({
                    field: "Invalid filter value."
                })

            queryset = queryset.filter(
                **{field: value}
            )

        favorite = params.get("favorite")

        if favorite is not None:

            queryset = queryset.filter(
                is_favorite=parse_boolean(favorite)
            )

        available = params.get("available")

        if available is not None:

            if parse_boolean(available):

                queryset = queryset.filter(
                    laundry_status="CLEAN",
                    is_archived=False,
                )

            else:

                queryset = queryset.exclude(
                    laundry_status="CLEAN",
                    is_archived=False,
                )

        for field in [
            "brand",
            "fabric",
            "color_name",
            "size",
        ]:

            value = params.get(field, "").strip()

            if value:

                if len(value) > 100:
                    raise serializers.ValidationError({
                        field: "Filter is too long."
                    })

                queryset = queryset.filter(
                    **{
                        f"{field}__iexact": value
                    }
                )

        search = params.get(
            "search",
            "",
        ).strip()

        if len(search) > 100:

            raise serializers.ValidationError({
                "search": "Search is too long."
            })

        if search:

            queryset = queryset.filter(
                Q(name__icontains=search)
                | Q(brand__icontains=search)
                | Q(fabric__icontains=search)
                | Q(color_name__icontains=search)
            )

        ordering = params.get(
            "ordering",
            "-created_at",
        )

        supported_ordering = {
            "created_at",
            "-created_at",
            "name",
            "-name",
            "purchase_price",
            "-purchase_price",
            "wear_count",
            "-wear_count",
            "last_worn",
            "-last_worn",
        }

        if ordering not in supported_ordering:

            raise serializers.ValidationError({
                "ordering": "Unsupported sorting option."
            })

        return queryset.order_by(
            ordering,
            "-id",
        )

    def perform_create(self, serializer):

        serializer.save(
            owner=self.request.user
        )

    def update_single_field(
        self,
        serializer_class,
        request,
    ):

        item = self.get_object()

        serializer = serializer_class(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        for key, value in serializer.validated_data.items():
            setattr(item, key, value)

        item.save(
            update_fields=[
                *serializer.validated_data.keys(),
                "updated_at",
            ]
        )

        return Response({
            "success": True,
            "item": self.get_serializer(item).data,
        })

    @action(
        detail=True,
        methods=["post"],
    )
    def favorite(self, request, pk=None):

        return self.update_single_field(
            FavoriteSerializer,
            request,
        )

    @action(
        detail=True,
        methods=["post"],
    )
    def archive(self, request, pk=None):

        return self.update_single_field(
            ArchiveSerializer,
            request,
        )

    @action(
        detail=True,
        methods=["post"],
    )
    def laundry(self, request, pk=None):

        return self.update_single_field(
            LaundrySerializer,
            request,
        )

    @action(
        detail=False,
        methods=["get"],
    )
    def statistics(self, request):

        owner = request.user

        all_items = WardrobeItem.objects.filter(
            owner=owner
        )

        active = all_items.filter(
            is_archived=False
        )

        totals = active.aggregate(

            total_items=Count("id"),

            favorites=Count(
                "id",
                filter=Q(is_favorite=True),
            ),

            clean=Count(
                "id",
                filter=Q(laundry_status="CLEAN"),
            ),

            worn=Count(
                "id",
                filter=Q(laundry_status="WORN"),
            ),

            washing=Count(
                "id",
                filter=Q(laundry_status="WASHING"),
            ),

            drying=Count(
                "id",
                filter=Q(laundry_status="DRYING"),
            ),

            total_value=Sum("purchase_price"),
        )

        totals["total_value"] = str(
            totals["total_value"]
            or Decimal("0.00")
        )

        categories = list(
            active.values("category")
            .annotate(count=Count("id"))
            .order_by("-count", "category")
        )

        colors = list(
            active.exclude(color_name="")
            .values("color_name", "color_hex")
            .annotate(count=Count("id"))
            .order_by("-count", "color_name")[:10]
        )

        return Response({

            "success": True,

            **totals,

            "currency": "PKR",

            "archived": all_items.filter(
                is_archived=True
            ).count(),

            "saved_outfits": SavedOutfit.objects.filter(
                owner=owner
            ).count(),

            "outfit_plans": OutfitPlan.objects.filter(
                owner=owner
            ).count(),

            "wear_records": WearHistory.objects.filter(
                owner=owner
            ).count(),

            "categories": categories,

            "top_colors": colors,

        })

    @action(
        detail=False,
        methods=["get"],
    )
    def config(self, request):

        def choices(items):

            return [
                {
                    "value": value,
                    "label": label,
                }
                for value, label in items
            ]

        return Response({

            "success": True,

            "categories": choices(
                WardrobeItem.Category.choices
            ),

            "seasons": choices(
                WardrobeItem.Season.choices
            ),

            "clothing_types": choices(
                WardrobeItem.ClothingType.choices
            ),

            "conditions": choices(
                WardrobeItem.Condition.choices
            ),

            "laundry_statuses": choices(
                WardrobeItem.LaundryStatus.choices
            ),

            "occasions": [
                "casual",
                "office",
                "wedding",
                "eid",
                "party",
                "formal",
                "everyday",
                "traditional",
            ],

            "currency": "PKR",

            "image_formats": [
                "JPEG", "PNG", "WEBP",
            ],

            "max_image_mb": 10,

        })
