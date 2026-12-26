from django.urls import path
from .views import VirtualTryOnView, TryOnStatusView

from .history import History, HistoryImage, HistoryDelete

from .history import WardrobeLink

from .monitor import Monitor

urlpatterns = [
    path(
        "admin/monitor/",
        Monitor.as_view(),
        name="tryon-monitor",
    ),
    path(
        "history/<uuid:pk>/wardrobe/",
        WardrobeLink.as_view(),
        name="tryon-wardrobe",
    ),
    path("history/", History.as_view(), name="tryon-history"),
    path("history/<uuid:pk>/image/", HistoryImage.as_view(), name="tryon-history-image"),
    path("history/<uuid:pk>/", HistoryDelete.as_view(), name="tryon-history-delete"),
    path("status/", TryOnStatusView.as_view()),
    path("generate/<int:product_id>/", VirtualTryOnView.as_view()),
]
