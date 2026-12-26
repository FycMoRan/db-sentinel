"""DRF 统一异常处理：把数据库保护性删除和数据冲突转换为清晰的 4xx 响应。"""

from __future__ import annotations

import logging

from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("db_sentinel")


def api_exception_handler(exc, context):
    if isinstance(exc, ProtectedError):
        return Response(
            {
                "detail": (
                    "该对象仍被其他数据引用，无法删除。说明：实例采用软删除以保留资产历史，"
                    "已软删除实例及其探测/轮换记录仍会阻止集群删除；部门下存在集群或历史统计时"
                    "同样会被阻止。"
                )
            },
            status=status.HTTP_409_CONFLICT,
        )
    if isinstance(exc, IntegrityError):
        logger.warning("database integrity error: %s", exc.__class__.__name__)
        return Response(
            {"detail": "数据冲突：唯一约束或外键约束校验失败，请检查后重试。"},
            status=status.HTTP_409_CONFLICT,
        )
    return exception_handler(exc, context)
