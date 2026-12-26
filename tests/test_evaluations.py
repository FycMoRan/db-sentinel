"""系统评测服务、邮件告警、任务计划与 API 测试。"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from apps.credentials.models import CredentialStatus
from apps.credentials.rotation import provision_credential
from apps.evaluations import services
from apps.evaluations.models import (
    EvaluationEmailStatus,
    EvaluationRun,
    EvaluationStatus,
    EvaluationTrigger,
)
from apps.evaluations.tasks import run_hourly_evaluation
from apps.statistics.models import DailyInstanceStatistic

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_mailbox():
    mail.outbox.clear()
    yield
    mail.outbox.clear()


def _passing_checks():
    return [
        services.CheckSpec(
            "database", "平台数据库连接", lambda: services.CheckOutcome(True, "连接正常")
        )
    ]


def _failing_checks(message: str = "连接失败：Connection refused"):
    return [
        services.CheckSpec(
            "database",
            "平台数据库连接",
            lambda: services.CheckOutcome(False, message),
        )
    ]


def test_evaluation_success_has_no_email(monkeypatch):
    monkeypatch.setattr(services, "_build_checks", _passing_checks)
    run = services.run_evaluation()

    assert run.status == EvaluationStatus.SUCCESS
    assert run.total_checks == 1
    assert run.failed_checks == 0
    assert run.passed_checks == 1
    assert run.email_status == EvaluationEmailStatus.NOT_REQUIRED
    assert run.finished_at is not None
    assert run.results.count() == 1
    assert run.results.get().passed is True
    assert mail.outbox == []


def test_evaluation_failure_sends_alert_to_configured_email(monkeypatch):
    monkeypatch.setattr(services, "_build_checks", _failing_checks)
    run = services.run_evaluation()

    assert run.status == EvaluationStatus.FAILED
    assert run.total_checks == 1
    assert run.failed_checks == 1
    assert run.email_status == EvaluationEmailStatus.SENT
    assert run.recipients == "alerts@example.com"
    assert len(mail.outbox) == 1

    message = mail.outbox[0]
    assert message.to == ["alerts@example.com"]
    assert "评测告警" in message.subject
    assert "平台数据库连接" in message.body
    assert "连接失败：Connection refused" in message.body
    assert f"#{run.pk}" in message.body


def test_evaluation_email_is_not_configured_without_smtp_password(settings, monkeypatch):
    settings.EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    settings.EMAIL_HOST_PASSWORD = ""
    monkeypatch.setattr(services, "_build_checks", _failing_checks)

    run = services.run_evaluation()
    assert run.status == EvaluationStatus.FAILED
    assert run.email_status == EvaluationEmailStatus.NOT_CONFIGURED
    assert "EMAIL_HOST_PASSWORD" in run.email_error
    assert mail.outbox == []


def test_email_send_exception_is_recorded(monkeypatch):
    def broken_send_mail(*args, **kwargs):
        raise RuntimeError("SMTP server refused connection")

    monkeypatch.setattr(services, "send_mail", broken_send_mail)
    monkeypatch.setattr(services, "_build_checks", _failing_checks)

    run = services.run_evaluation()
    assert run.status == EvaluationStatus.FAILED
    assert run.email_status == EvaluationEmailStatus.FAILED
    assert "SMTP server refused connection" in run.email_error
    assert mail.outbox == []


def test_daily_statistics_check_reports_missing_snapshot(clusters):
    outcome = services._check_daily_statistics()
    assert outcome.passed is False
    assert "尚未生成" in outcome.message

    DailyInstanceStatistic.objects.create(
        department=clusters["rd_mysql"].department,
        cluster=clusters["rd_mysql"],
        statistic_date=timezone.localdate(),
        instance_count=0,
        active_instance_count=0,
    )
    outcome = services._check_daily_statistics()
    assert outcome.passed is True
    assert "1 条" in outcome.message


def test_credential_check_flags_rotation_failure_and_overdue(instances):
    credential = provision_credential(
        instance=instances["rd"], username="app_user", password="InitialPass@123456"
    )
    credential.status = CredentialStatus.FAILED
    credential.last_error = "Connection refused"
    credential.save(update_fields=["status", "last_error"])

    outcome = services._make_credential_check(credential.pk)()
    assert outcome.passed is False
    assert "Connection refused" in outcome.message

    credential.status = CredentialStatus.ACTIVE
    credential.last_error = ""
    credential.next_rotation_at = timezone.now() - timedelta(hours=3)
    credential.save(update_fields=["status", "last_error", "next_rotation_at"])
    outcome = services._make_credential_check(credential.pk)()
    assert outcome.passed is False
    assert "逾" in outcome.message


def test_instance_check_reports_login_failure(instances, monkeypatch):
    provision_credential(
        instance=instances["rd"], username="app_user", password="InitialPass@123456"
    )
    monkeypatch.setattr(
        services,
        "evaluate_target",
        lambda host, port: {
            "success": True,
            "latency_ms": 1.23,
            "error": "",
            "resolved_ip": "127.0.0.1",
        },
    )

    class RejectingAdapter:
        def verify_connection(self, **kwargs):
            return False

    monkeypatch.setattr(services, "get_adapter", lambda db_type: RejectingAdapter())

    outcome = services._make_instance_check(instances["rd"].pk)()
    assert outcome.passed is False
    assert "无法登录" in outcome.message
    assert outcome.detail["latency_ms"] == 1.23


def test_evaluation_api_permissions_and_manual_run(admin_client, operator_client, monkeypatch):
    monkeypatch.setattr(services, "_build_checks", _passing_checks)

    assert operator_client.get("/api/evaluations/").status_code == 403
    assert operator_client.post("/api/evaluations/run/").status_code == 403

    listing = admin_client.get("/api/evaluations/")
    assert listing.status_code == 200
    assert listing.data["count"] == 0

    response = admin_client.post("/api/evaluations/run/")
    assert response.status_code == 200
    assert response.data["status"] == EvaluationStatus.SUCCESS
    assert response.data["trigger_type"] == EvaluationTrigger.MANUAL
    assert response.data["total_checks"] == 1
    assert len(response.data["results"]) == 1
    assert EvaluationRun.objects.count() == 1


def test_send_test_email_command():
    from io import StringIO

    from django.core.management import call_command

    output = StringIO()
    call_command("send_test_email", stdout=output)
    assert "测试邮件已发送" in output.getvalue()
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["alerts@example.com"]


def test_hourly_evaluation_task_and_beat_schedule(settings, monkeypatch):
    monkeypatch.setattr(services, "_build_checks", _passing_checks)
    result = run_hourly_evaluation.delay().get()
    assert result["status"] == "success"
    assert result["run_id"]
    assert EvaluationRun.objects.filter(pk=result["run_id"]).exists()

    schedule = settings.CELERY_BEAT_SCHEDULE["hourly-system-evaluation"]
    assert schedule["task"] == "apps.evaluations.tasks.run_hourly_evaluation"
    assert schedule["schedule"].minute == {15}
