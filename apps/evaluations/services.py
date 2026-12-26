"""系统评测服务。

评测内容：
1. 平台 PostgreSQL 连接；
2. Redis 连接；
3. 未执行的数据库迁移；
4. 今日是否已生成每日统计快照；
5. 每个启用且已登记凭证的实例：TCP 可达性 + 使用平台凭证真实登录目标数据库；
6. 每条启用实例凭证的状态、轮换是否长时间卡住、轮换是否逾期。

只要存在失败检查项，就把失败检查项和脱敏后的错误原因发送到
``EVALUATION_ALERT_RECIPIENTS`` 配置的收件人。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from time import perf_counter
from typing import Any

import redis
from django.conf import settings
from django.core.mail import send_mail
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from apps.connectivity.services import evaluate_target
from apps.credentials.adapters import get_adapter
from apps.credentials.encryption import CredentialEncryptor
from apps.credentials.models import CredentialStatus, InstanceCredential
from apps.evaluations.models import (
    EvaluationEmailStatus,
    EvaluationResult,
    EvaluationRun,
    EvaluationStatus,
    EvaluationTrigger,
)
from apps.instances.models import DatabaseInstance
from apps.statistics.models import DailyInstanceStatistic
from common.locks import get_lock
from common.utils import sanitize_error_message

logger = logging.getLogger("db_sentinel")

EVALUATION_LOCK_NAME = "system-evaluation"


class EvaluationLocked(RuntimeError):
    """已有评测正在执行。"""


@dataclass(frozen=True)
class CheckOutcome:
    passed: bool
    message: str = ""
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CheckSpec:
    key: str
    name: str
    func: Callable[[], CheckOutcome]


def _secret_values() -> list[str]:
    secrets = [getattr(settings, "EMAIL_HOST_PASSWORD", "")]
    for config in getattr(settings, "ROTATION_ADMIN_CREDENTIALS", {}).values():
        secrets.append(config.get("password", ""))
    return [value for value in secrets if value]


def _safe_error(exc: object) -> str:
    return sanitize_error_message(exc, _secret_values())[:2000]


def _check_platform_database() -> CheckOutcome:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # noqa: BLE001
        return CheckOutcome(False, f"平台数据库连接失败：{_safe_error(exc)}")
    return CheckOutcome(True, "平台数据库连接正常")


def _check_redis() -> CheckOutcome:
    client = None
    try:
        client = redis.Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
        )
        client.ping()
    except Exception as exc:  # noqa: BLE001
        return CheckOutcome(False, f"Redis 连接失败：{_safe_error(exc)}")
    finally:
        if client is not None:
            client.close()
    return CheckOutcome(True, "Redis 连接正常")


def _check_pending_migrations() -> CheckOutcome:
    try:
        executor = MigrationExecutor(connection)
        plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception as exc:  # noqa: BLE001
        return CheckOutcome(False, f"读取迁移状态失败：{_safe_error(exc)}")
    if plan:
        pending = [f"{migration.app_label}.{migration.name}" for migration, _ in plan]
        preview = ", ".join(pending[:5])
        return CheckOutcome(
            False,
            f"存在 {len(pending)} 个尚未执行的数据库迁移：{preview}",
            {"pending": pending[:50], "count": len(pending)},
        )
    return CheckOutcome(True, "数据库迁移已全部执行")


def _check_daily_statistics() -> CheckOutcome:
    today = timezone.localdate()
    try:
        rows = DailyInstanceStatistic.objects.filter(statistic_date=today).count()
    except Exception as exc:  # noqa: BLE001
        return CheckOutcome(False, f"读取每日统计失败：{_safe_error(exc)}")
    if rows == 0:
        return CheckOutcome(False, f"今天（{today}）尚未生成每日统计快照")
    return CheckOutcome(True, f"今天（{today}）已生成 {rows} 条统计快照", {"rows": rows})


def _make_instance_check(instance_id: int) -> Callable[[], CheckOutcome]:
    def check() -> CheckOutcome:
        instance = (
            DatabaseInstance.objects.select_related("credential")
            .filter(pk=instance_id, is_deleted=False)
            .first()
        )
        if instance is None:
            return CheckOutcome(False, "实例已被删除或不存在")
        credential = getattr(instance, "credential", None)
        if credential is None:
            return CheckOutcome(False, "实例尚未登记凭证，无法验证数据库登录")

        try:
            probe = evaluate_target(instance.host, instance.port)
        except Exception as exc:  # noqa: BLE001
            return CheckOutcome(False, f"TCP 探测失败：{_safe_error(exc)}")
        if not probe["success"]:
            return CheckOutcome(
                False,
                f"TCP 连接失败：{probe['error'] or '未知网络错误'}",
                {"host": instance.host, "port": instance.port},
            )

        try:
            password = CredentialEncryptor().decrypt(credential.encrypted_password)
            adapter = get_adapter(instance.db_type)
            login_ok = adapter.verify_connection(
                host=instance.host,
                port=instance.port,
                username=credential.username,
                password=password,
                account_host=credential.account_host,
            )
        except Exception as exc:  # noqa: BLE001
            return CheckOutcome(False, f"数据库账号验证异常：{_safe_error(exc)}")

        detail = {
            "host": instance.host,
            "port": instance.port,
            "latency_ms": probe.get("latency_ms"),
            "username": credential.username,
        }
        if not login_ok:
            return CheckOutcome(
                False,
                "TCP 端口可达，但平台登记的账号密码无法登录目标数据库（可能密码不一致）",
                detail,
            )
        return CheckOutcome(
            True,
            f"TCP 可达且数据库账号 {credential.username} 登录验证通过",
            detail,
        )

    return check


def _make_credential_check(credential_id: int) -> Callable[[], CheckOutcome]:
    def check() -> CheckOutcome:
        credential = (
            InstanceCredential.objects.select_related("instance")
            .filter(
                pk=credential_id,
                instance__is_deleted=False,
                instance__is_active=True,
            )
            .first()
        )
        if credential is None:
            return CheckOutcome(False, "凭证已不存在或所属实例已停用")
        now = timezone.now()
        problems: list[str] = []

        if credential.status == CredentialStatus.FAILED:
            problems.append(f"上次密码轮换失败：{credential.last_error or '没有记录错误原因'}")
        elif credential.status == CredentialStatus.RECONCILIATION_REQUIRED:
            problems.append(f"密码轮换待人工核对：{credential.last_error or '需要核对目标库真实密码'}")
        elif credential.status in (CredentialStatus.CHANGING, CredentialStatus.VERIFYING):
            stale_before = now - timedelta(
                minutes=settings.EVALUATION_STALE_ROTATION_MINUTES
            )
            if credential.updated_at < stale_before:
                problems.append(
                    f"密码轮换状态已持续超过 {settings.EVALUATION_STALE_ROTATION_MINUTES} 分钟，可能卡住"
                )

        if credential.instance.rotation_enabled:
            if credential.next_rotation_at is None:
                problems.append("已开启自动轮换，但没有设置下次轮换时间")
            else:
                overdue_before = now - timedelta(
                    minutes=settings.EVALUATION_OVERDUE_GRACE_MINUTES
                )
                if credential.next_rotation_at < overdue_before:
                    problems.append(
                        "自动轮换已逾期："
                        f"计划时间 {timezone.localtime(credential.next_rotation_at):%Y-%m-%d %H:%M}"
                    )

        detail = {
            "status": credential.status,
            "version": credential.version,
            "next_rotation_at": credential.next_rotation_at.isoformat()
            if credential.next_rotation_at
            else None,
            "rotation_enabled": credential.instance.rotation_enabled,
        }
        if problems:
            return CheckOutcome(False, "；".join(problems), detail)

        if credential.status == CredentialStatus.DISABLED:
            return CheckOutcome(True, "凭证已停用，无需告警", detail)
        message = "凭证状态正常"
        if credential.status in (CredentialStatus.CHANGING, CredentialStatus.VERIFYING):
            message += "（轮换进行中）"
        return CheckOutcome(True, message, detail)

    return check


def _build_checks() -> list[CheckSpec]:
    checks = [
        CheckSpec("platform_database", "平台数据库连接", _check_platform_database),
        CheckSpec("redis", "Redis 连接", _check_redis),
        CheckSpec("pending_migrations", "数据库迁移状态", _check_pending_migrations),
        CheckSpec("daily_statistics", "今日统计快照", _check_daily_statistics),
    ]

    credentials = (
        InstanceCredential.objects.filter(
            instance__is_deleted=False, instance__is_active=True
        )
        .select_related("instance")
        .order_by("id")
    )
    for credential in credentials:
        checks.append(
            CheckSpec(
                f"instance:{credential.instance_id}",
                f"实例连通性与登录：{credential.instance.name}",
                _make_instance_check(credential.instance_id),
            )
        )
        checks.append(
            CheckSpec(
                f"credential:{credential.pk}",
                f"凭证状态：{credential.instance.name} / {credential.username}",
                _make_credential_check(credential.pk),
            )
        )
    return checks


def run_evaluation(
    trigger_type: str = EvaluationTrigger.SCHEDULED,
    triggered_by=None,
) -> EvaluationRun:
    """执行一轮评测并落库；存在异常时发送邮件。"""
    lock = get_lock(
        EVALUATION_LOCK_NAME,
        ttl=settings.EVALUATION_LOCK_TTL_SECONDS,
    )
    if not lock.acquire():
        raise EvaluationLocked("已有评测任务正在执行，本次跳过。")

    try:
        run = EvaluationRun.objects.create(
            trigger_type=trigger_type,
            triggered_by=triggered_by if getattr(triggered_by, "pk", None) else None,
            status=EvaluationStatus.RUNNING,
            started_at=timezone.now(),
        )

        results: list[EvaluationResult] = []
        setup_started = perf_counter()
        try:
            specs = _build_checks()
        except Exception as exc:  # noqa: BLE001
            results.append(
                EvaluationResult.objects.create(
                    run=run,
                    check_key="evaluation_setup",
                    name="评测初始化",
                    passed=False,
                    message=f"无法构建评测检查项：{_safe_error(exc)}",
                    detail={},
                    duration_ms=round((perf_counter() - setup_started) * 1000, 2),
                )
            )
            return _finalize_run(run, results)

        for spec in specs:
            started = perf_counter()
            try:
                outcome = spec.func()
            except Exception as exc:  # noqa: BLE001
                outcome = CheckOutcome(False, f"检查执行异常：{_safe_error(exc)}")
            results.append(
                EvaluationResult.objects.create(
                    run=run,
                    check_key=spec.key[:100],
                    name=spec.name[:200],
                    passed=outcome.passed,
                    message=str(outcome.message or "")[:2000],
                    detail=outcome.detail or {},
                    duration_ms=round((perf_counter() - started) * 1000, 2),
                )
            )
        return _finalize_run(run, results)
    finally:
        lock.release()


def _finalize_run(run: EvaluationRun, results: list[EvaluationResult]) -> EvaluationRun:
    failed = sum(1 for result in results if not result.passed)
    run.total_checks = len(results)
    run.failed_checks = failed
    run.status = EvaluationStatus.FAILED if failed else EvaluationStatus.SUCCESS
    run.finished_at = timezone.now()
    run.save(
        update_fields=[
            "total_checks",
            "failed_checks",
            "status",
            "finished_at",
        ]
    )
    if failed:
        _send_evaluation_alert(run)
    return run


def _email_not_configured_reason() -> str:
    recipients = list(getattr(settings, "EVALUATION_ALERT_RECIPIENTS", []))
    if not recipients:
        return "未配置 EVALUATION_ALERT_RECIPIENTS"
    backend = getattr(settings, "EMAIL_BACKEND", "")
    if "smtp.EmailBackend" in backend and not getattr(settings, "EMAIL_HOST_PASSWORD", ""):
        return "未配置 EMAIL_HOST_PASSWORD（QQ 邮箱 SMTP 授权码）"
    return ""


def _build_alert_body(run: EvaluationRun) -> str:
    failed_results = list(
        run.results.filter(passed=False).order_by("id")
    )
    lines = [
        "系统评测发现以下问题：",
        "",
        f"评测编号：#{run.pk}",
        f"开始时间：{timezone.localtime(run.started_at):%Y-%m-%d %H:%M:%S}",
        f"检查总数：{run.total_checks}",
        f"异常数量：{run.failed_checks}",
        "",
    ]
    for index, result in enumerate(failed_results, start=1):
        lines.append(f"{index}. [{result.name}]")
        lines.append(f"   问题原因：{result.message or '未记录错误原因'}")
        lines.append("")
    lines.append("请登录系统查看评测详情并处理异常。")
    return "\n".join(lines)


def _send_evaluation_alert(run: EvaluationRun) -> None:
    recipients = list(getattr(settings, "EVALUATION_ALERT_RECIPIENTS", []))
    run.recipients = ", ".join(recipients)[:500]
    missing = _email_not_configured_reason()
    if missing:
        run.email_status = EvaluationEmailStatus.NOT_CONFIGURED
        run.email_error = missing
        run.save(update_fields=["recipients", "email_status", "email_error"])
        logger.warning("evaluation #%s alert not sent: %s", run.pk, missing)
        return

    subject = (
        "[数据库实例管理系统] 评测告警："
        f"{run.failed_checks} 项异常 "
        f"({timezone.localtime(run.started_at):%Y-%m-%d %H:%M})"
    )
    try:
        sent = send_mail(
            subject,
            _build_alert_body(run),
            settings.DEFAULT_FROM_EMAIL,
            recipients,
            fail_silently=False,
        )
    except Exception as exc:  # noqa: BLE001
        run.email_status = EvaluationEmailStatus.FAILED
        run.email_error = _safe_error(exc)
        run.save(update_fields=["recipients", "email_status", "email_error"])
        logger.exception("evaluation #%s alert email failed", run.pk)
        return

    if sent:
        run.email_status = EvaluationEmailStatus.SENT
        run.email_error = ""
    else:
        run.email_status = EvaluationEmailStatus.FAILED
        run.email_error = "邮件后端没有发送任何邮件。"
    run.save(update_fields=["recipients", "email_status", "email_error"])


def send_task_failure_alert(exc: Exception) -> None:
    """评测任务自身异常（例如数据库不可用）时的兜底告警邮件。"""
    recipients = list(getattr(settings, "EVALUATION_ALERT_RECIPIENTS", []))
    missing = _email_not_configured_reason()
    if missing:
        logger.error("evaluation task failure email not sent: %s", missing)
        return
    body = (
        "系统评测任务执行失败，未能完成检查：\n\n"
        f"错误原因：{_safe_error(exc)}\n"
        f"发生时间：{timezone.localtime(timezone.now()):%Y-%m-%d %H:%M:%S}\n"
    )
    try:
        send_mail(
            "[数据库实例管理系统] 评测任务执行失败",
            body,
            settings.DEFAULT_FROM_EMAIL,
            recipients,
            fail_silently=False,
        )
    except Exception:  # noqa: BLE001
        logger.exception("failed to send evaluation task failure email")
