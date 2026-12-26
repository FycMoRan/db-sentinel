"""幂等初始化演示数据。

用法：
    python manage.py seed_demo
    python manage.py seed_demo --skip-stats

注意：脚本不会覆盖已存在的用户密码和已存在的凭证密码，避免把已经轮换过的
目标库密码重置；若需要从零重建演示环境，请使用全新的 Docker 数据卷。
首次创建管理员时，账号和密码分别读取 .env 中的 SEED_ADMIN_USERNAME、
SEED_ADMIN_PASSWORD，不在源码中保存任何真实账号。
"""

from __future__ import annotations

import os

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import User, UserRole
from apps.clusters.models import Cluster, DatabaseType
from apps.credentials.models import InstanceCredential
from apps.credentials.rotation import provision_credential
from apps.departments.models import Department
from apps.instances.models import DatabaseInstance, Environment, InstanceStatus
from apps.statistics.services import calculate_daily_statistics

ADMIN_USERNAME = os.environ.get("SEED_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("SEED_ADMIN_PASSWORD", "")


class Command(BaseCommand):
    help = "创建初始管理员、部门/集群/实例/凭证，并生成当天统计快照（幂等）。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--skip-stats",
            action="store_true",
            help="跳过当天统计快照生成（Redis 不可用时可用）。",
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            self._seed_users_and_assets()
        self.stdout.write(self.style.SUCCESS("管理员、部门、集群、实例已就绪。"))

        if not options["skip_stats"]:
            result = calculate_daily_statistics()
            self.stdout.write(self.style.SUCCESS(f"当天统计：{result}"))

        self.stdout.write("初始化数据准备完成。")

    def _seed_users_and_assets(self) -> None:
        departments = {}
        for code, name, description in [
            ("rd", "研发部", "负责用户、订单等核心业务数据库。"),
            ("ops", "运维部", "负责监控与基础设施数据库。"),
            ("data", "数据部", "负责数据分析与报表数据库。"),
        ]:
            department, _ = Department.objects.get_or_create(
                code=code, defaults={"name": name, "description": description}
            )
            departments[code] = department

        admin, created = User.objects.get_or_create(
            username=ADMIN_USERNAME,
            defaults={
                "email": "",
                "role": UserRole.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            if not ADMIN_USERNAME or not ADMIN_PASSWORD:
                raise CommandError(
                    "请先在 .env 中配置 SEED_ADMIN_USERNAME 和 SEED_ADMIN_PASSWORD。"
                )
            admin.set_password(ADMIN_PASSWORD)
            admin.save(update_fields=["password"])

        clusters = {}
        for code, name, dept_code, db_type, description in [
            ("user-cluster", "用户数据库集群", "rd", DatabaseType.MYSQL, "用户业务 MySQL 集群"),
            ("order-cluster", "订单数据库集群", "rd", DatabaseType.MYSQL, "订单业务 MySQL 集群"),
            (
                "analysis-cluster",
                "分析数据库集群",
                "data",
                DatabaseType.POSTGRESQL,
                "数据分析 PostgreSQL 集群",
            ),
            (
                "monitor-cluster",
                "监控数据库集群",
                "ops",
                DatabaseType.POSTGRESQL,
                "运维监控 PostgreSQL 集群",
            ),
        ]:
            cluster, _ = Cluster.objects.get_or_create(
                code=code,
                defaults={
                    "name": name,
                    "department": departments[dept_code],
                    "db_type": db_type,
                    "description": description,
                },
            )
            clusters[code] = cluster

        mysql_host = os.environ.get("DEMO_MYSQL_HOST", "127.0.0.1")
        mysql_port = int(os.environ.get("DEMO_MYSQL_PORT", "3309"))
        pg_host = os.environ.get("DEMO_PG_HOST", "127.0.0.1")
        pg_port = int(os.environ.get("DEMO_PG_PORT", "5435"))

        def seed_instance(
            cluster_code: str,
            name: str,
            host: str,
            port: int,
            environment: str,
            *,
            description: str,
            is_active: bool = True,
        ) -> DatabaseInstance:
            cluster = clusters[cluster_code]
            instance = (
                DatabaseInstance.objects.filter(
                    cluster=cluster, name=name, is_deleted=False
                )
                .order_by("id")
                .first()
            )
            if instance is None:
                instance = DatabaseInstance.objects.create(
                    name=name,
                    host=host,
                    port=port,
                    db_type=cluster.db_type,
                    cluster=cluster,
                    environment=environment,
                    status=InstanceStatus.ACTIVE if is_active else InstanceStatus.OFFLINE,
                    description=description,
                    is_active=is_active,
                )
            else:
                # 仅刷新演示用可达目标的地址（本地与 Docker 使用的 host 不同）
                if name in {"user-db-01", "analysis-db-01"}:
                    instance.host = host
                    instance.port = port
                    instance.is_active = True
                    instance.status = InstanceStatus.ACTIVE
                    instance.save(update_fields=["host", "port", "is_active", "status", "updated_at"])
            return instance

        mysql_instance = seed_instance(
            "user-cluster",
            "user-db-01",
            mysql_host,
            mysql_port,
            Environment.PROD,
            description="用户业务数据库。",
        )
        seed_instance(
            "user-cluster",
            "user-db-02",
            "198.51.100.12",
            3306,
            Environment.TEST,
            description="用户业务测试实例。",
        )
        seed_instance(
            "order-cluster",
            "order-db-01",
            "198.51.100.21",
            3306,
            Environment.PROD,
            description="订单业务数据库。",
        )
        pg_instance = seed_instance(
            "analysis-cluster",
            "analysis-db-01",
            pg_host,
            pg_port,
            Environment.PROD,
            description="数据分析数据库。",
        )
        seed_instance(
            "monitor-cluster",
            "monitor-db-01",
            "198.51.100.31",
            5432,
            Environment.STAGING,
            description="监控业务数据库。",
        )

        self._seed_credential(
            mysql_instance,
            username="app_user",
            password=os.environ.get("MYSQL_PASSWORD", "DemoUser@123456"),
        )
        self._seed_credential(
            pg_instance,
            username=os.environ.get("DEMO_PG_USER", "demo_pg"),
            password=os.environ.get("DEMO_PG_PASSWORD", "DemoPg@123456"),
        )

    def _seed_credential(self, instance: DatabaseInstance, *, username: str, password: str):
        if InstanceCredential.objects.filter(instance=instance).exists():
            return
        provision_credential(
            instance=instance,
            username=username,
            password=password,
            account_host="%",
        )
