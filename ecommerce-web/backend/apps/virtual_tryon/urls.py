from django.urls import path
from .views import VirtualTryOnView, TryOnStatusView

urlpatterns = [
    path("status/", TryOnStatusView.as_view()),
    path("generate/<int:product_id>/", VirtualTryOnView.as_view()),
]
