 
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.account_security.signup_services import start_email_signup

from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    RegisterSerializer,
    UserSerializer,
)


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    throttle_scope = "signup_otp_verify"

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = start_email_signup(
            serializer.validated_data
        )

        return Response(
            result,
            status=status.HTTP_200_OK,
        )


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    http_method_names = [
        "get",
        "patch",
        "head",
        "options",
    ]

    def get_object(self):
        return self.request.user


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "message": "Logged out successfully.",
            },
            status=status.HTTP_200_OK,
        )

class VerifySignupView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "register"

    def post(self, request):
        from rest_framework import serializers
        from apps.account_security.signup_services import (
            verify_email_signup,
        )

        class VerifySerializer(serializers.Serializer):
            email = serializers.EmailField()
            code = serializers.RegexField(
                regex=r"^[0-9]{6}$",
                max_length=6,
            )

        serializer = VerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = verify_email_signup(
            email=serializer.validated_data["email"],
            code=serializer.validated_data["code"],
        )

        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "message": "Email verified. Account created successfully.",
                "user": UserSerializer(user).data,
                "tokens": {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
            },
            status=status.HTTP_201_CREATED,
        )

