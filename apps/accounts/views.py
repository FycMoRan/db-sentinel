"""认证接口：登录换取 Token、退出、当前用户。"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import update_last_login
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import ExpiringTokenAuthentication
from apps.accounts.serializers import LoginSerializer, TokenResponseSerializer, UserSerializer
from common.audit import record_audit


class LoginView(APIView):
    """POST /api/auth/login/ -> {token, user}。

    使用 DRF Token 认证：客户端在后续请求携带 Authorization: Token <key>。
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=LoginSerializer, responses={200: TokenResponseSerializer}, auth=[])
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request=request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response({"detail": "用户名或密码错误。"}, status=status.HTTP_400_BAD_REQUEST)
        if not user.is_active:
            return Response({"detail": "账号已被禁用。"}, status=status.HTTP_403_FORBIDDEN)

        ttl_hours = int(getattr(settings, "AUTH_TOKEN_TTL_HOURS", 0) or 0)
        if ttl_hours > 0:
            # 登录入口不走 TokenAuthentication，必须主动清理已过期 Token，
            # 否则 get_or_create 会把一个已过期的 Token 原样返回。
            expired_before = timezone.now() - timedelta(hours=ttl_hours)
            Token.objects.filter(user=user, created__lt=expired_before).delete()
        token, _ = Token.objects.get_or_create(user=user)
        expires_at = (
            token.created + timedelta(hours=ttl_hours) if ttl_hours > 0 else None
        )
        update_last_login(None, user)
        record_audit(user=user, action="login", object_type="user", object_id=user.pk, request=request)
        return Response(
            {
                "token": token.key,
                "expires_at": expires_at,
                "user": UserSerializer(user).data,
            }
        )


class LogoutView(APIView):
    """POST /api/auth/logout/：删除当前 Token，使 SPA 会话失效。"""

    authentication_classes = [ExpiringTokenAuthentication]
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        if isinstance(request.auth, Token):
            request.auth.delete()
        record_audit(user=request.user, action="logout", object_type="user", object_id=request.user.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)
