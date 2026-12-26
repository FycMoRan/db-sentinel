"""请求耗时中间件。

1. 使用 time.perf_counter() 测量单调、高精度的时间间隔（不受系统时间调整影响）；
2. 无论请求成功还是抛出异常都会在 finally 中计时；
3. 响应头返回 X-Request-Duration-Ms 与 X-Request-ID，便于链路排查；
4. 日志写入失败不会影响正常响应；不记录请求体、查询串、Authorization 等敏感信息。
"""

from __future__ import annotations

import logging
import re
import time
import uuid

from django.conf import settings

logger = logging.getLogger("db_sentinel")

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not settings.REQUEST_LOG_ENABLED or self._should_skip(request.path):
            return self.get_response(request)

        start = time.perf_counter()
        request_id = self._request_id(request)
        response = None
        try:
            response = self.get_response(request)
            return response
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            status_code = getattr(response, "status_code", 500)
            if response is not None:
                response["X-Request-Duration-Ms"] = f"{duration_ms:.2f}"
                response["X-Request-ID"] = request_id
            self._write_log(request, status_code, duration_ms, request_id)

    @staticmethod
    def _should_skip(path: str) -> bool:
        return any(path.startswith(prefix) for prefix in settings.REQUEST_LOG_SKIP_PREFIXES)

    @staticmethod
    def _client_ip(request) -> str:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded:
            return forwarded.split(",")[0].strip()[:64]
        return (request.META.get("REMOTE_ADDR") or "")[:64]

    @staticmethod
    def _request_id(request) -> str:
        candidate = request.headers.get("X-Request-ID", "")
        if REQUEST_ID_RE.match(candidate or ""):
            return candidate
        return uuid.uuid4().hex

    def _write_log(self, request, status_code: int, duration_ms: float, request_id: str) -> None:
        # 局部 import 避免 App 加载阶段访问模型注册表
        from apps.observability.models import RequestLog

        try:
            RequestLog.objects.create(
                method=request.method[:10],
                path=request.path[:500],
                status_code=status_code,
                duration_ms=round(duration_ms, 3),
                request_id=request_id,
                client_ip=self._client_ip(request),
            )
        except Exception:  # noqa: BLE001 - 监控日志失败不能影响业务响应
            logger.exception("failed to persist request timing log: %s %s", request.method, request.path)
