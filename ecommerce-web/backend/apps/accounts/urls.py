 
from django.urls import path

from .views import (
    ProfileView,
    RegisterView,
    VerifySignupView,
)


app_name = "accounts"


urlpatterns = [
    path(
        "register/",
        RegisterView.as_view(),
        name="register",
    ),

    path(
        "register/verify/",
        VerifySignupView.as_view(),
        name="register-verify",
    ),

    path(
        "me/",
        ProfileView.as_view(),
        name="profile",
    ),
]
