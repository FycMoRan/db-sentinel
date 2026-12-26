"""手动清理历史请求耗时日志。

用法：
    python manage.py prune_request_logs --dry-run
    python manage.py prune_request_logs --days 30 --batch-size 5000
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.observability.cleanup import cleanup_expired_request_logs


class Command(BaseCommand):
    help = "按保留天数清理 RequestLog（Celery Beat 每天 03:30 自动执行）。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=None,
            help="保留最近多少天；默认读取 REQUEST_LOG_RETENTION_DAYS（0 表示关闭清理）。",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=None,
            help="每批删除行数；默认读取 REQUEST_LOG_CLEANUP_BATCH_SIZE。",
        )
        parser.add_argument("--dry-run", action="store_true", help="只统计不删除。")

    def handle(self, *args, **options):
        result = cleanup_expired_request_logs(
            retention_days=options["days"],
            batch_size=options["batch_size"],
            dry_run=options["dry_run"],
        )
        if result["status"] == "dry_run":
            self.stdout.write(
                self.style.WARNING(
                    f"dry-run：保留 {result['retention_days']} 天，"
                    f"将删除 {result['would_delete']} 条（cutoff={result['cutoff']}）。"
                )
            )
            return
        if result["status"] == "success":
            self.stdout.write(
                self.style.SUCCESS(
                    f"清理完成：删除 {result['deleted']} 条，"
                    f"保留 {result['retention_days']} 天，批次 {result['batches']}。"
                )
            )
            return
        self.stdout.write(self.style.WARNING(f"清理未执行：{result}"))
