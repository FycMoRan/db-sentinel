"""生产 / Docker 运行配置。"""

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

DEBUG = False

# 生产环境启动即校验关键密钥配置，避免带着空密钥或开发密钥上线
if not CREDENTIAL_ENCRYPTION_KEY:  # noqa: F405
    raise ImproperlyConfigured("生产环境必须配置 CREDENTIAL_ENCRYPTION_KEY")
try:
    Fernet(CREDENTIAL_ENCRYPTION_KEY.encode())  # noqa: F405
except (ValueError, TypeError) as exc:
    raise ImproperlyConfigured(
        "CREDENTIAL_ENCRYPTION_KEY 必须是合法的 Fernet key（32 字节 urlsafe-base64）。"
    ) from exc
for legacy_key in CREDENTIAL_ENCRYPTION_OLD_KEYS:  # noqa: F405
    try:
        Fernet(legacy_key.encode())
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(
            "CREDENTIAL_ENCRYPTION_OLD_KEYS 中的每一项都必须是合法的 Fernet key。"
        ) from exc
if "insecure" in SECRET_KEY.lower() or len(SECRET_KEY) < 32:  # noqa: F405
    raise ImproperlyConfigured("生产环境 SECRET_KEY 必须是长度不少于 32 位的随机串")

# 本地 Docker 默认使用 HTTP；若前置 Nginx/TLS，可再开启 HTTPS 重定向和安全 Cookie
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
