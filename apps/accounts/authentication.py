"""带过期时间的 DRF Token 认证。"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class ExpiringTokenAuthentication(TokenAuthentication):
    """在 DRF 原生 Token 基础上增加有效期。

    - ``AUTH_TOKEN_TTL_HOURS <= 0`` 时退化为永不过期；
    - 过期 Token 会被删除，后续请求统一返回 401，前端自动回到登录页；
    - 不引入刷新令牌，重新登录会签发新 Token；Token 表仍然是 DRF 的一对一结构。
    """

    def authenticate_credentials(self, key):
        user, token = super().authenticate_credentials(key)
        ttl_hours = int(getattr(settings, "AUTH_TOKEN_TTL_HOURS", 0) or 0)
        if ttl_hours > 0 and token.created < timezone.now() - timedelta(hours=ttl_hours):
            token.delete()
            raise AuthenticationFailed("Token 已过期，请重新登录。")
        return user, token
