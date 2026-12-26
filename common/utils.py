"""通用工具函数。"""

from __future__ import annotations

from collections.abc import Iterable


def is_truthy(value: object) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def get_client_ip(request) -> str:
    if request is None:
        return ""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.META.get("REMOTE_ADDR") or "")[:64]


def sanitize_error_message(message: object, secrets: Iterable[str] = ()) -> str:
    """移除错误信息中的密码并截断，保证错误可以入库/入日志但不泄露凭证。"""
    text = str(message or "").replace("\r", " ").replace("\n", " ").strip()
    for secret in secrets:
        if secret:
            text = text.replace(str(secret), "***")
    return text[:1000]
