"""每日实例统计测试。"""

from __future__ import annotations

from datetime import date

import pytest
from django.conf import settings

from apps.clusters.models import Cluster
from apps.instances.models import DatabaseInstance
from apps.statistics.models import DailyInstanceStatistic
from apps.statistics.services import calculate_daily_statistics
from apps.statistics.tasks import calculate_statistics

pytestmark = pytest.mark.django_db


def test_statistics_aggregate_department_and_cluster_counts(
    clusters, instances
):
    DatabaseInstance.objects.create(
        name="inactive-db",
        host="198.51.100.80",
        port=3306,
        db_type="mysql",
        cluster=clusters["rd_mysql"],
        is_active=False,
    )
    DatabaseInstance.objects.create(
        name="deleted-db",
        host="198.51.100.81",
        port=3306,
        db_type="mysql",
        cluster=clusters["rd_mysql"],
        is_deleted=True,
        is_active=False,
    )
    # 空集群也应生成 0 值记录，保证报表维度完整
    Cluster.objects.create(
        name="空集群",
        code="empty-cluster",
        department=clusters["rd_mysql"].department,
        db_type="mysql",
    )

    day = date(2026, 1, 15)
    result = calculate_daily_statistics(day)
    assert result["status"] == "success"
    assert result["records"] == 3
    assert result["instance_count"] == 3  # rd: active + inactive, data: 1, 已软删除不计入
    assert result["active_instance_count"] == 2

    rows = {
        row.cluster.code: row for row in DailyInstanceStatistic.objects.filter(statistic_date=day)
    }
    assert rows["user-cluster-test"].instance_count == 2
    assert rows["user-cluster-test"].active_instance_count == 1
    assert rows["analysis-cluster-test"].instance_count == 1
    assert rows["empty-cluster"].instance_count == 0
    assert rows["user-cluster-test"].department_id == clusters["rd_mysql"].department_id


def test_statistics_is_idempotent_and_atomic(clusters, instances):
    day = date(2026, 1, 16)
    first = calculate_daily_statistics(day)
    second = calculate_daily_statistics(day)
    assert first["status"] == second["status"] == "success"
    assert DailyInstanceStatistic.objects.filter(statistic_date=day).count() == 2

    # 数据变化后重算，覆盖而非追加当天快照
    DatabaseInstance.objects.create(
        name="new-db",
        host="198.51.100.90",
        port=3306,
        db_type="mysql",
        cluster=clusters["rd_mysql"],
    )
    third = calculate_daily_statistics(day)
    assert third["records"] == 2
    assert DailyInstanceStatistic.objects.filter(statistic_date=day).count() == 2
    row = DailyInstanceStatistic.objects.get(
        statistic_date=day, cluster=clusters["rd_mysql"]
    )
    assert row.instance_count == 2


def test_statistics_task_and_beat_schedule(clusters, instances):
    task_result = calculate_statistics.delay("2026-01-17")
    assert task_result.get()["records"] == 2
    assert DailyInstanceStatistic.objects.filter(statistic_date=date(2026, 1, 17)).exists()

    schedule = settings.CELERY_BEAT_SCHEDULE
    rotation = schedule["rotate-passwords-every-12h"]
    overdue = schedule["rotate-overdue-passwords"]
    statistics = schedule["daily-instance-statistics"]
    connectivity = schedule["scheduled-connectivity-checks"]
    cleanup = schedule["cleanup-request-logs"]
    assert rotation["task"] == "apps.credentials.tasks.rotate_all_passwords"
    assert rotation["schedule"].hour == {0, 12}
    assert rotation["schedule"].minute == {0}
    assert overdue["task"] == "apps.credentials.tasks.rotate_due_passwords"
    assert overdue["schedule"].minute == {0, 10, 20, 30, 40, 50}
    assert statistics["task"] == "apps.statistics.tasks.calculate_statistics"
    assert statistics["schedule"].hour == {0}
    assert statistics["schedule"].minute == {0}
    assert connectivity["task"] == "apps.connectivity.tasks.scheduled_connectivity_checks"
    assert cleanup["task"] == "apps.observability.tasks.cleanup_request_logs"
    assert cleanup["schedule"].hour == {3}
    assert cleanup["schedule"].minute == {30}


def test_statistics_api_scope_and_calculate_permissions(
    admin_client, dept_admin_client, clusters, instances, departments
):
    calculate_daily_statistics(date(2026, 1, 18))
    day = "2026-01-18"

    admin_list = admin_client.get(f"/api/statistics/?date={day}")
    assert admin_list.status_code == 200
    assert len(admin_list.data["results"]) == 2

    dept_list = dept_admin_client.get(f"/api/statistics/?date={day}")
    assert dept_list.status_code == 200
    assert {row["department"] for row in dept_list.data["results"]} == {
        departments["rd"].id
    }

    forbidden = dept_admin_client.post("/api/statistics/calculate/", {}, format="json")
    assert forbidden.status_code == 403

    manual = admin_client.post(
        "/api/statistics/calculate/", {"date": "2026-01-19"}, format="json"
    )
    assert manual.status_code == 200
    assert manual.data["status"] == "success"
    assert DailyInstanceStatistic.objects.filter(statistic_date=date(2026, 1, 19)).exists()


def test_cluster_with_statistics_cannot_be_deleted(admin_client, clusters):
    empty = Cluster.objects.create(
        name="临时空集群",
        code="temp-empty",
        department=clusters["rd_mysql"].department,
        db_type="mysql",
    )
    calculate_daily_statistics(date(2026, 1, 20))
    response = admin_client.delete(f"/api/clusters/{empty.pk}/")
    assert response.status_code == 409
