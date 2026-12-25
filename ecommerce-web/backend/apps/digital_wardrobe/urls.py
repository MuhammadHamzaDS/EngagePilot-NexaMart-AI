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
