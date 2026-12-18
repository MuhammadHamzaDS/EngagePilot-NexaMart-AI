from django.urls import path

from .views import whatsapp_flow_endpoint
from .session_views import WhatsAppFlowSessionCreateView

app_name = "whatsapp_flows"

urlpatterns = [
    path(
        "endpoint/",
        whatsapp_flow_endpoint,
        name="endpoint",
    ),
    path(
        "session/create/",
        WhatsAppFlowSessionCreateView.as_view(),
        name="session-create",
    ),
]
