"""项目级视图：SPA 首页与健康检查。"""

from __future__ import annotations

import logging

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

logger = logging.getLogger("db_sentinel")

APP_VERSION = "1.0.0"


def index(request):
    """返回单页控制台；登录、路由与数据加载全部由前端通过 Token API 完成。"""
    return render(request, "index.html")


def health(request):
    """健康检查：数据库是硬依赖，Redis 不可用时至少保证同步 API 仍可工作。"""
    checks = {"database": "ok", "redis": "ok"}
    http_status = 200

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:  # noqa: BLE001
        logger.exception("health check: database unavailable")
        checks["database"] = "error"
        http_status = 503

    try:
        import redis

        client = redis.Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1
        )
        try:
            client.ping()
        finally:
            client.close()
    except Exception:  # noqa: BLE001
        logger.warning("health check: redis unavailable")
        checks["redis"] = "unavailable"

    overall = "ok" if all(value == "ok" for value in checks.values()) else "degraded"
    if http_status == 503:
        overall = "error"
    return JsonResponse(
        {
            "status": overall,
            "version": APP_VERSION,
            "time": timezone.now().isoformat(),
            "checks": checks,
        },
        status=http_status,
    )
