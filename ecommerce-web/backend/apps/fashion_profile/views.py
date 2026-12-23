from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from rest_framework import serializers, status
from rest_framework.permissions import (
    IsAuthenticated,
    BasePermission,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import FashionProfile
from .serializers import FashionProfileSerializer


class IsCustomer(BasePermission):
    message = "Only customers can manage a fashion profile."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == "CUSTOMER"
        )


class MyFashionProfileView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsCustomer,
    ]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(
            request, response, *args, **kwargs
        )
        response["Cache-Control"] = "private, no-store"
        return response

    def get(self, request):
        profile = FashionProfile.objects.filter(
            user=request.user
        ).first()

        return Response({
            "success": True,
            "exists": profile is not None,
            "profile": (
                FashionProfileSerializer(profile).data
                if profile else None
            ),
        })

    @transaction.atomic
    def save_profile(self, request, create_only=False):
        user = get_user_model().objects.select_for_update().get(
            pk=request.user.pk
        )

        profile = FashionProfile.objects.select_for_update().filter(
            user=user
        ).first()

        if create_only and profile:
            return Response(
                {
                    "success": False,
                    "error": "Fashion profile already exists.",
                },
                status=status.HTTP_409_CONFLICT,
            )

        created = profile is None

        serializer = FashionProfileSerializer(
            profile,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)

        try:
            profile = serializer.save(user=user)
        except ValidationError as exc:
            raise serializers.ValidationError(
                getattr(exc, "message_dict", exc.messages)
            ) from exc

        return Response(
            {
                "success": True,
                "exists": True,
                "message": (
                    "Fashion profile created successfully."
                    if created else
                    "Fashion profile updated successfully."
                ),
                "profile": FashionProfileSerializer(profile).data,
            },
            status=201 if created else 200,
        )

    def post(self, request):
        return self.save_profile(request, create_only=True)

    def patch(self, request):
        return self.save_profile(request)

    @transaction.atomic
    def delete(self, request):
        user = get_user_model().objects.select_for_update().get(
            pk=request.user.pk
        )

        FashionProfile.objects.filter(user=user).delete()

        return Response({
            "success": True,
            "exists": False,
            "profile": None,
            "message": "Fashion profile deleted successfully.",
        })
