from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.exceptions import TokenError

from .login_protection import (
    get_client_ip,
    is_ip_blocked,
    record_failed_attempt,
    clear_failed_attempts,
)
from .authentication import blacklist_access_token
from .serializers import RegisterSerializer, LoginSerializer

class RegisterView(generics.CreateAPIView):

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def create(self, request, *args, **kwargs):

        # 1. Receive data sent by the frontend.
        serializer = self.get_serializer(data=request.data)

        # 2. Validate the received data.
        serializer.is_valid(raise_exception=True)

        # 3. Create and save the user.
        user = serializer.save()

        # 4. Return the registration result.
        return Response(
            {
                "message": "ثبت‌نام با موفقیت انجام شد.",
                "user": {
                    "id": user.id,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                    "username": user.username,
                    "email": user.email,
                    "phone_number": user.phone_number,
                    "role": {
                        "name": user.role.name,
                        "code": user.role.code
                    }
                }
            },
            status=status.HTTP_201_CREATED
        )

class LoginView(generics.GenericAPIView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        ip_address = get_client_ip(request)

        # Reject requests from blocked IP addresses.
        if ip_address is not None and is_ip_blocked(ip_address):
            return Response(
                {"detail": "نام کاربری، ایمیل یا رمز عبور اشتباه است."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        serializer = self.get_serializer(data=request.data)

        try:
            serializer.is_valid(raise_exception=True)

        except AuthenticationFailed:
            if ip_address is not None:
                record_failed_attempt(ip_address)

            return Response(
                {"detail": "نام کاربری، ایمیل یا رمز عبور اشتباه است."},
                status=status.HTTP_401_UNAUTHORIZED
            )

        user = serializer.validated_data["user"]

        # Clear failed attempts after successful login.
        if ip_address is not None:
            clear_failed_attempts(ip_address)

        refresh = RefreshToken.for_user(user)
        access = refresh.access_token

        return Response({
            "message": "ورود با موفقیت انجام شد.",
            "tokens": {
                "refresh": str(refresh),
                "access": str(access)
            },
            "user": {
                "id": user.id,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "username": user.username,
                "email": user.email,
                "role": {
                    "name": user.role.name,
                    "code": user.role.code
                }
            }
        }, status=status.HTTP_200_OK)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get("refresh")

        if not refresh_token:
            return Response(
                {"detail": "توکن خروج ارسال نشده است."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # اعتبارسنجی Refresh Token
            refresh = RefreshToken(refresh_token)

            # بررسی تعلق Refresh Token به همان کاربر
            refresh_user_id = refresh.get("user_id")

            if (
                refresh_user_id is None
                or str(refresh_user_id) != str(request.user.pk)
            ):
                return Response(
                    {"detail": "توکن خروج معتبر نیست."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # دریافت Access Token احراز هویت شده
            access_token = request.auth

            jti = access_token.get("jti")
            expires_at = access_token.get("exp")

            if not jti or not expires_at:
                return Response(
                    {"detail": "اطلاعات توکن معتبر نیست."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # باطل کردن Refresh Token
            refresh.blacklist()

            # ثبت شناسه Access Token در Cache
            blacklist_access_token(jti, expires_at)

        except TokenError:
            return Response(
                {"detail": "توکن خروج نامعتبر یا قبلاً باطل شده است."},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            {"message": "خروج با موفقیت انجام شد."},
            status=status.HTTP_200_OK
        )