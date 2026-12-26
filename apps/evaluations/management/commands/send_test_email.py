"""发送一封测试邮件，验证 QQ 邮箱 SMTP 授权码是否配置正确。

用法：
    python manage.py send_test_email
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError

from apps.evaluations.services import _email_not_configured_reason, _safe_error


class Command(BaseCommand):
    help = "向 EVALUATION_ALERT_RECIPIENTS 发送一封测试邮件，用于检查邮箱配置。"

    def handle(self, *args, **options):
        missing = _email_not_configured_reason()
        if missing:
            raise CommandError(f"邮箱未配置：{missing}")

        recipients = list(settings.EVALUATION_ALERT_RECIPIENTS)
        try:
            sent = send_mail(
                "[数据库实例管理系统] 邮箱配置测试",
                "这是一封测试邮件。收到本邮件说明系统评测告警的 SMTP 配置可用。",
                settings.DEFAULT_FROM_EMAIL,
                recipients,
                fail_silently=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"测试邮件发送失败：{_safe_error(exc)}") from exc

        if not sent:
            raise CommandError("邮件后端没有发送任何邮件。")
        self.stdout.write(self.style.SUCCESS(f"测试邮件已发送至：{', '.join(recipients)}"))
