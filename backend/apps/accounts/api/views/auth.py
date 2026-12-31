"""Authentication and self-service views."""

from django.contrib.auth import login, logout
from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.serializers.auth import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    PasswordResetResponseSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
)
from apps.accounts.api.serializers.invitation import InvitationPublicSerializer
from apps.accounts.api.serializers.user import UserSerializer
from apps.accounts.services.auth_service import authenticate_user, register_account
from apps.accounts.services.invitation_service import (
    accept_invitation,
    get_invitation_for_token,
)
from apps.accounts.services.member_service import update_own_profile
from apps.accounts.services.password_reset_service import (
    request_password_reset,
    reset_password_with_code,
)

PASSWORD_RESET_REQUESTED = {
    "message": (
        "If an account exists for that email, we sent a 6-digit reset code. "
        "Check your inbox and spam folder."
    )
}


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_account(**serializer.validated_data)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=LoginSerializer, responses={200: UserSerializer})
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(**serializer.validated_data)
        login(request, user)
        # Make sure the browser receives the CSRF cookie for authenticated requests.
        get_token(request)
        return Response(UserSerializer(user).data)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset_request"

    @extend_schema(
        request=PasswordResetRequestSerializer,
        responses={200: PasswordResetResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(
            email=serializer.validated_data["email"],
            request=request,
        )
        return Response(PASSWORD_RESET_REQUESTED, status=status.HTTP_200_OK)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset_confirm"

    @extend_schema(
        request=PasswordResetConfirmSerializer,
        responses={200: PasswordResetResponseSerializer},
    )
    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reset_password_with_code(
            email=serializer.validated_data["email"],
            code=serializer.validated_data["code"],
            new_password=serializer.validated_data["password"],
            request=request,
        )
        return Response(
            {"message": "Your password has been reset. You can now sign in."},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    """Return the signed-in user, or 204 when no one is signed in.

    The frontend calls this on every page load. A normal empty answer avoids a
    403 in the browser console for signed-out visitors on public pages.
    """

    permission_classes = [AllowAny]

    @extend_schema(responses={200: UserSerializer, 204: None})
    def get(self, request: Request) -> Response:
        if not request.user.is_authenticated:
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(UserSerializer(request.user).data)


class MeProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSerializer})
    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=ProfileUpdateSerializer, responses={200: UserSerializer})
    def patch(self, request: Request) -> Response:
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = update_own_profile(
            user=request.user,
            data=serializer.validated_data,
            request=request,
        )
        return Response(UserSerializer(user).data)


class InvitationPublicView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"

    @extend_schema(responses={200: InvitationPublicSerializer})
    def get(self, request: Request, token: str) -> Response:
        invitation = get_invitation_for_token(token)
        return Response(InvitationPublicSerializer(invitation).data)


class InvitationAcceptView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=None, responses={200: UserSerializer})
    def post(self, request: Request, token: str) -> Response:
        user = accept_invitation(
            raw_token=token,
            user=request.user,
            request=request,
        )
        return Response(UserSerializer(user).data)
