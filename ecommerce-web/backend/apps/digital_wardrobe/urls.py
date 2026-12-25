
from django.urls import path

from .image_views import WardrobeImageView


app_name = "digital_wardrobe"


urlpatterns = [

    path(
        "items/<int:pk>/image/",
        WardrobeImageView.as_view(),
        name="item-image",
    ),

]
