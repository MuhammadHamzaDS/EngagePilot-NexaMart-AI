from django.urls import path
from .views import MyFashionProfileView

app_name = "fashion_profile"

urlpatterns = [
    path(
        "me/",
        MyFashionProfileView.as_view(),
        name="my-fashion-profile",
    ),
]
