"""密码轮换服务与状态机。

目标数据库和平台 PostgreSQL 是两个独立的事务管理器，无法用本地事务保证
“改目标库密码”和“写平台凭证”原子完成。因此采用显式状态机：

    ACTIVE / PENDING / FAILED
        -> CHANGING（修改目标库密码）
        -> VERIFYING（新密码连接验证）
        -> ACTIVE（加密写回平台凭证 + 写成功日志）
    失败分支：
        -> FAILED（可确认目标库尚未被修改，允许重试）
        -> RECONCILIATION_REQUIRED（无法确认目标库状态，禁止盲目重试）

Celery 任务可能重复投递，Redis 分布式锁与状态检查共同保证同一凭证不会被并发轮换。
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from apps.credentials.adapters import AdapterConfigurationError, get_adapter
from apps.credentials.encryption import (
    CredentialEncryptor,
    generate_password,
)
from apps.credentials.models import (
    CredentialRotationLog,
    CredentialStatus,
    InstanceCredential,
    RotationStatus,
    RotationTrigger,
)
from common.locks import get_lock
from common.utils import sanitize_error_message

logger = logging.getLogger("db_sentinel")

# 这些异常文本说明错误发生在 ALTER 执行前，目标库密码确定没有变化，可安全重试
_PRE_EXECUTION_MARKERS = (
    "can't connect",
    "could not connect",
    "connection refused",
    "connection timed out",
    "timed out",
    "timeout expired",
    "network is unreachable",
    "unknown server host",
    "name or service not known",
    "nodename nor servname",
    "access denied",
    "authentication failed",
    "password authentication failed",
    "does not exist",
    "syntax error",
    "unknown database",
    "permission denied",
    "command denied",
    "not authorized",
    "未配置",
    "暂不支持",
    "非法的",
)


def next_rotation_time(now: datetime | None = None) -> datetime:
    """返回下一个固定轮换窗口（每天 00:00 / 12:00，Asia/Shanghai）。

    Celery Beat 在 00:00 与 12:00 固定触发，因此展示的“下次轮换时间”指向下一个窗口，
    而不是简单 now + 12h，避免与 Beat 调度错位。
    """
    current = timezone.localtime(now or timezone.now())
    midnight = current.replace(hour=0, minute=0, second=0, microsecond=0)
    noon = midnight.replace(hour=12)
    if current < noon:
        return noon
    return (midnight + timedelta(days=1)).replace(hour=0)


def current_rotation_window(now: datetime | None = None) -> datetime:
    """返回当前所在的 12 小时轮换窗口起点（00:00 或 12:00，Asia/Shanghai）。

    预留 5 分钟容差：Beat 可能因机器时钟在整点前几毫秒触发，若不加容差会被误判为
    上一个窗口，导致成功轮换后的凭证被跳过整个 12 小时窗口。
    """
    current = timezone.localtime(now or timezone.now()) + timedelta(minutes=5)
    midnight = current.replace(hour=0, minute=0, second=0, microsecond=0)
    noon = midnight.replace(hour=12)
    return noon if current >= noon else midnight


def _safe_error(exc: Exception, extra_secrets: list[str] | None = None) -> str:
    secrets: list[str] = list(extra_secrets or [])
    for config in settings.ROTATION_ADMIN_CREDENTIALS.values():
        if config.get("password"):
            secrets.append(config["password"])
    return sanitize_error_message(exc, secrets)


def _is_definite_pre_execution_error(exc: Exception) -> bool:
    if isinstance(exc, (AdapterConfigurationError, ValueError, ImproperlyConfigured)):
        return True
    text = str(exc).lower()
    return any(marker in text for marker in _PRE_EXECUTION_MARKERS)


def provision_credential(
    *,
    instance,
    username: str,
    password: str,
    account_host: str = "%",
    status: str = CredentialStatus.ACTIVE,
) -> InstanceCredential:
    """登记一条新凭证：仅加密保存，永不落明文。"""
    if instance.is_deleted:
        raise ValueError("已软删除的实例不能登记凭证。")
    if InstanceCredential.objects.filter(instance=instance).exists():
        raise ValueError("该实例已登记凭证，请使用轮换或核对流程更新密码。")
    encryptor = CredentialEncryptor()
    now = timezone.now()
    return InstanceCredential.objects.create(
        instance=instance,
        username=username,
        account_host=account_host,
        encrypted_password=encryptor.encrypt(password),
        version=1,
        status=status,
        rotated_at=None,
        next_rotation_at=next_rotation_time(now),
    )


def rotate_credential(
    credential_id: int,
    trigger_type: str = RotationTrigger.MANUAL,
    task_id: str = "",
    triggered_by=None,
) -> dict:
    """执行单个实例凭证的完整轮换流程，返回脱敏后的结果。"""
    lock = get_lock(f"credential-rotation:{credential_id}")
    try:
        acquired = lock.acquire()
    except Exception:  # noqa: BLE001
        logger.exception("credential %s rotation lock failed", credential_id)
        return {"status": "lock_unavailable", "error": "分布式锁服务不可用，本次轮换未执行。"}

    if not acquired:
        logger.info("credential %s rotation skipped: lock already held", credential_id)
        return {"status": "skipped", "reason": "该凭证正在被其他 Worker 轮换。"}

    try:
        credential = (
            InstanceCredential.objects.select_related(
                "instance", "instance__cluster", "instance__cluster__department"
            )
            .filter(pk=credential_id)
            .first()
        )
        if credential is None:
            return {"status": "not_found", "error": "凭证不存在。"}

        instance = credential.instance
        if instance.is_deleted or not instance.is_active:
            return {"status": "skipped", "reason": "实例已停用或已软删除。"}
        if not instance.rotation_enabled:
            return {"status": "skipped", "reason": "该实例未启用自动密码轮换。"}
        if credential.status in (
            CredentialStatus.RECONCILIATION_REQUIRED,
            CredentialStatus.CHANGING,
            CredentialStatus.VERIFYING,
        ):
            return {
                "status": "blocked",
                "reason": "凭证处于轮换中或待人工核对状态，请先完成核对。",
            }
        if credential.status == CredentialStatus.DISABLED:
            return {"status": "skipped", "reason": "凭证已停用。"}

        # 定时轮换按“12 小时窗口”幂等：同一窗口内已经成功轮换过的凭证不再重复执行。
        # Beat 重复投递或父任务重复调度时，即使两个任务先后拿到锁，也不会在
        # 同一个 00:00/12:00 窗口内连续改密两次。
        if trigger_type == RotationTrigger.SCHEDULED:
            window_start = current_rotation_window()
            if credential.rotated_at and credential.rotated_at >= window_start:
                return {
                    "status": "skipped",
                    "reason": "本 12 小时轮换窗口内已完成轮换，跳过重复调度。",
                }
        return _execute_rotation(
            credential,
            trigger_type=trigger_type,
            task_id=task_id,
            triggered_by=triggered_by,
        )
    finally:
        lock.release()


def _execute_rotation(
    credential: InstanceCredential,
    trigger_type: str,
    task_id: str,
    triggered_by=None,
) -> dict:
    instance = credential.instance
    old_version = credential.version
    started_at = timezone.now()

    # 任何可能在目标库改密后失败的环境问题，都要在改密前暴露。
    try:
        encryptor = CredentialEncryptor()
        adapter = get_adapter(instance.db_type)
        new_password = generate_password()
    except Exception as exc:  # noqa: BLE001
        safe_msg = _safe_error(exc)
        _record_unsuccessful(
            credential,
            old_version=old_version,
            status=CredentialStatus.FAILED,
            error_message=safe_msg,
            started_at=started_at,
            trigger_type=trigger_type,
            task_id=task_id,
            triggered_by=triggered_by,
        )
        return {"status": RotationStatus.FAILED, "error": safe_msg}

    credential.status = CredentialStatus.CHANGING
    credential.last_error = ""
    credential.save(update_fields=["status", "last_error", "updated_at"])

    try:
        adapter.change_password(
            host=instance.host,
            port=instance.port,
            username=credential.username,
            new_password=new_password,
            account_host=credential.account_host,
        )
    except Exception as exc:  # noqa: BLE001
        safe_msg = _safe_error(exc, [new_password])
        failed_status = (
            CredentialStatus.FAILED
            if _is_definite_pre_execution_error(exc)
            else CredentialStatus.RECONCILIATION_REQUIRED
        )
        _record_unsuccessful(
            credential,
            old_version=old_version,
            status=failed_status,
            error_message=safe_msg,
            started_at=started_at,
            trigger_type=trigger_type,
            task_id=task_id,
            triggered_by=triggered_by,
        )
        logger.warning("credential %s change_password failed: %s", credential.pk, safe_msg)
        return {"status": failed_status, "error": safe_msg}

    # 目标库密码已经变更；此后的任何失败都不能盲目重试覆写。
    credential.status = CredentialStatus.VERIFYING
    credential.save(update_fields=["status", "updated_at"])

    try:
        verified = adapter.verify_connection(
            host=instance.host,
            port=instance.port,
            username=credential.username,
            password=new_password,
            account_host=credential.account_host,
        )
        if not verified:
            raise RuntimeError("使用新密码连接目标数据库失败。")
    except Exception as exc:  # noqa: BLE001
        safe_msg = _safe_error(exc, [new_password])
        _record_unsuccessful(
            credential,
            old_version=old_version,
            status=CredentialStatus.RECONCILIATION_REQUIRED,
            error_message=safe_msg,
            started_at=started_at,
            trigger_type=trigger_type,
            task_id=task_id,
            triggered_by=triggered_by,
        )
        logger.warning("credential %s verification failed: %s", credential.pk, safe_msg)
        return {"status": CredentialStatus.RECONCILIATION_REQUIRED, "error": safe_msg}

    put_at = timezone.now()
    try:
        encrypted_password = encryptor.encrypt(new_password)
        with transaction.atomic():
            credential.encrypted_password = encrypted_password
            credential.version = old_version + 1
            credential.status = CredentialStatus.ACTIVE
            credential.rotated_at = put_at
            credential.next_rotation_at = next_rotation_time(put_at)
            credential.last_error = ""
            credential.save(
                update_fields=[
                    "encrypted_password",
                    "version",
                    "status",
                    "rotated_at",
                    "next_rotation_at",
                    "last_error",
                    "updated_at",
                ]
            )
            CredentialRotationLog.objects.create(
                instance=instance,
                triggered_by=triggered_by if getattr(triggered_by, "pk", None) else None,
                old_version=old_version,
                new_version=credential.version,
                status=RotationStatus.SUCCESS,
                trigger_type=trigger_type,
                task_id=task_id,
                started_at=started_at,
                finished_at=put_at,
            )
    except Exception as exc:  # noqa: BLE001
        safe_msg = _safe_error(exc, [new_password])
        _record_unsuccessful(
            credential,
            old_version=old_version,
            status=CredentialStatus.RECONCILIATION_REQUIRED,
            error_message=f"目标库密码已变更，但平台凭证写回失败：{safe_msg}",
            started_at=started_at,
            trigger_type=trigger_type,
            task_id=task_id,
            triggered_by=triggered_by,
        )
        logger.exception("credential %s platform commit failed", credential.pk)
        return {
            "status": CredentialStatus.RECONCILIATION_REQUIRED,
            "error": "目标库密码已变更，但平台凭证写回失败，请人工核对。",
        }

    logger.info("credential %s rotated to v%d", credential.pk, credential.version)
    return {
        "status": RotationStatus.SUCCESS,
        "old_version": old_version,
        "new_version": credential.version,
        "rotated_at": put_at.isoformat(),
    }


def _record_unsuccessful(
    credential: InstanceCredential,
    *,
    old_version: int,
    status: str,
    error_message: str,
    started_at,
    trigger_type: str,
    task_id: str,
    triggered_by=None,
) -> None:
    """持久化失败/待核对状态；不写入任何明文密码。"""
    log_status = (
        RotationStatus.FAILED
        if status == CredentialStatus.FAILED
        else RotationStatus.RECONCILIATION_REQUIRED
    )
    try:
        with transaction.atomic():
            credential.status = status
            credential.last_error = error_message
            credential.save(update_fields=["status", "last_error", "updated_at"])
            CredentialRotationLog.objects.create(
                instance=credential.instance,
                triggered_by=triggered_by if getattr(triggered_by, "pk", None) else None,
                old_version=old_version,
                new_version=old_version,
                status=log_status,
                trigger_type=trigger_type,
                task_id=task_id,
                started_at=started_at,
                finished_at=timezone.now(),
                error_message=error_message,
            )
    except Exception:  # noqa: BLE001
        logger.exception("failed to persist rotation failure state for credential %s", credential.pk)


def reconcile_credential(
    credential_id: int,
    password: str,
    triggered_by=None,
) -> dict:
    """人工核对：验证调用方提供的“目标库当前真实密码”，验证通过后采纳并恢复 ACTIVE。"""
    lock = get_lock(f"credential-rotation:{credential_id}")
    try:
        acquired = lock.acquire()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("分布式锁服务不可用，请稍后重试。") from exc
    if not acquired:
        raise RuntimeError("该凭证正在被其他任务处理，请稍后重试。")

    try:
        credential = (
            InstanceCredential.objects.select_related("instance")
            .filter(pk=credential_id)
            .first()
        )
        if credential is None:
            raise ValueError("凭证不存在。")
        if credential.status not in (
            CredentialStatus.RECONCILIATION_REQUIRED,
            CredentialStatus.CHANGING,
            CredentialStatus.VERIFYING,
            CredentialStatus.FAILED,
        ):
            raise ValueError("当前凭证状态无需人工核对。")
        if credential.instance.is_deleted:
            raise ValueError("实例已软删除，不能恢复凭证。")

        try:
            encryptor = CredentialEncryptor()
            adapter = get_adapter(credential.instance.db_type)
            verified = adapter.verify_connection(
                host=credential.instance.host,
                port=credential.instance.port,
                username=credential.username,
                password=password,
                account_host=credential.account_host,
            )
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"无法验证目标数据库：{_safe_error(exc, [password])}") from exc
        if not verified:
            raise ValueError("提供的密码无法连接目标数据库，请确认真实密码后重试。")

        now = timezone.now()
        old_version = credential.version
        with transaction.atomic():
            new_version = old_version + 1
            credential.encrypted_password = encryptor.encrypt(password)
            credential.version = new_version
            credential.status = CredentialStatus.ACTIVE
            credential.rotated_at = now
            credential.next_rotation_at = next_rotation_time(now)
            credential.last_error = ""
            credential.save(
                update_fields=[
                    "encrypted_password",
                    "version",
                    "status",
                    "rotated_at",
                    "next_rotation_at",
                    "last_error",
                    "updated_at",
                ]
            )
            CredentialRotationLog.objects.create(
                instance=credential.instance,
                triggered_by=triggered_by if getattr(triggered_by, "pk", None) else None,
                old_version=old_version,
                new_version=new_version,
                status=RotationStatus.RECONCILED,
                trigger_type=RotationTrigger.MANUAL,
                started_at=now,
                finished_at=now,
                error_message="人工核对后采纳目标库当前密码。",
            )
        return {
            "status": "success",
            "credential_id": credential.pk,
            "version": new_version,
        }
    finally:
        lock.release()
