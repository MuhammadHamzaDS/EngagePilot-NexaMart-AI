
from django.urls import path

from .views import (
    OutfitConfigView,
    OutfitProductView,
    OutfitRecommendationView,
)


app_name = "outfit_recommender"


urlpatterns = [

    path(
        "config/",
        OutfitConfigView.as_view(),
        name="config",
    ),

    path(
        "products/",
        OutfitProductView.as_view(),
        name="products",
    ),

    path(
        "recommend/",
        OutfitRecommendationView.as_view(),
        name="recommend",
    ),
]
