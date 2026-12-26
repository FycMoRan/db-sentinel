"""操作审计辅助函数。

审计写入属于旁路逻辑：失败只记录日志，不影响主业务，但绝不接收密码类敏感字段。
"""

from __future__ import annotations

import logging

from common.utils import get_client_ip

logger = logging.getLogger("db_sentinel")


def record_audit(
    user=None,
    action: str = "",
    object_type: str = "",
    object_id=None,
    summary: str = "",
    department=None,
    metadata: dict | None = None,
    request=None,
) -> None:
    try:
        from apps.observability.models import AuditLog

        actor = user if getattr(user, "is_authenticated", False) else None
        actor_username = getattr(actor, "username", "") or ""
        department_id = getattr(department, "pk", department)
        if department_id is None and actor is not None:
            department_id = getattr(actor, "department_id", None)
        AuditLog.objects.create(
            actor=actor,
            actor_username=actor_username,
            department_id=department_id,
            action=action[:64],
            object_type=object_type[:64],
            object_id=str(object_id or "")[:64],
            summary=str(summary or "")[:255],
            metadata=metadata or {},
            ip_address=get_client_ip(request),
        )
    except Exception:  # noqa: BLE001 - 审计失败不应中断业务
        logger.exception("record_audit failed: action=%s object_type=%s", action, object_type)
