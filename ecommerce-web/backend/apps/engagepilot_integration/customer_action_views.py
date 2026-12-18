"""Private, service-authenticated customer-action endpoint."""
from rest_framework import serializers
from rest_framework.response import Response

from .customer_actions import CUSTOMER_ACTIONS, execute_customer_action
from .views import EngagePilotAPIView


class CustomerActionRequestSerializer(serializers.Serializer):
    verified_customer_id = serializers.CharField(max_length=150)
    action = serializers.ChoiceField(choices=sorted(CUSTOMER_ACTIONS))
    arguments = serializers.DictField(required=False, default=dict)


class CustomerActionView(EngagePilotAPIView):
    """Actions are allowed only for authenticated EngagePilot service calls."""

    def post(self, request):
        serializer = CustomerActionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        result = execute_customer_action(
            verified_customer_id=values["verified_customer_id"],
            action=values["action"],
            arguments=values["arguments"],
        )
        return Response(result)
