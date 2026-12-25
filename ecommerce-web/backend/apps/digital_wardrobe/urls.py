from .shopping_views import (
    ShoppingConfigView,
    ShoppingRecommendationView,
)

from .planner_views import (
    SavedOutfitListView,
    SavedOutfitDetailView,
    WeeklyPlannerView,
    PlanDetailView,
    MarkWornView,
    WearHistoryView,
)

from .recommendation_views import WardrobeRecommendationView

from django.urls import path

from rest_framework.routers import SimpleRouter

from .image_views import WardrobeImageView
from .views import WardrobeItemViewSet


app_name = "digital_wardrobe"


router = SimpleRouter()

router.register(
    "items",
    WardrobeItemViewSet,
    basename="wardrobe-item",
)


urlpatterns = [
    path(
        "shopping/config/",
        ShoppingConfigView.as_view(),
        name="shopping-config",
    ),

    path(
        "shopping/recommend/",
        ShoppingRecommendationView.as_view(),
        name="shopping-recommend",
    ),


    path(
        "outfits/",
        SavedOutfitListView.as_view(),
        name="saved-outfits",
    ),

    path(
        "outfits/<int:pk>/",
        SavedOutfitDetailView.as_view(),
        name="saved-outfit-detail",
    ),

    path(
        "outfits/<int:pk>/worn/",
        MarkWornView.as_view(),
        name="mark-outfit-worn",
    ),

    path(
        "planner/",
        WeeklyPlannerView.as_view(),
        name="weekly-planner",
    ),

    path(
        "planner/<int:pk>/",
        PlanDetailView.as_view(),
        name="planner-detail",
    ),

    path(
        "history/",
        WearHistoryView.as_view(),
        name="wear-history",
    ),


    path(
        "recommend/",
        WardrobeRecommendationView.as_view(),
        name="wardrobe-recommend",
    ),


    path(
        "items/<int:pk>/image/",
        WardrobeImageView.as_view(),
        name="item-image",
    ),

]

urlpatterns += router.urls
