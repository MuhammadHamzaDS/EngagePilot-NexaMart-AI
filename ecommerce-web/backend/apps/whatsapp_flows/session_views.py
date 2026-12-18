from rest_framework import serializers, status
from rest_framework.response import Response

from apps.engagepilot_integration.views import EngagePilotAPIView
from apps.engagepilot_integration.whatsapp_views import valid_phone_id

from .flow_sessions import create_flow_session


class FlowSessionCreateSerializer(serializers.Serializer):
    phone_number_id = serializers.RegexField(
        regex=r"^[0-9]{1,64}$",
        max_length=64,
    )

    wa_id = serializers.RegexField(
        regex=r"^[0-9]{7,32}$",
        max_length=32,
    )


class WhatsAppFlowSessionCreateView(EngagePilotAPIView):
    throttle_scope = "engagepilot_integration"

    def post(self, request):
        if not valid_phone_id(request):
            return Response(
                {"detail": "Invalid EngagePilot connection."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = FlowSessionCreateSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        flow_token = create_flow_session(
            phone_number_id=serializer.validated_data[
                "phone_number_id"
            ],
            wa_id=serializer.validated_data["wa_id"],
        )

        return Response(
            {
                "flow_token": flow_token,
                "expires_in_seconds": 900,
            },
            status=status.HTTP_201_CREATED,
        )
