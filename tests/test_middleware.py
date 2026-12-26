"""请求耗时中间件、审计日志与仪表盘测试。"""

from __future__ import annotations

import pytest

from apps.observability.models import AuditLog, RequestLog

pytestmark = pytest.mark.django_db


def test_request_timing_middleware_logs_and_sets_headers(admin_client):
    response = admin_client.get("/api/departments/")
    assert response.status_code == 200
    assert "X-Request-Duration-Ms" in response
    assert float(response["X-Request-Duration-Ms"]) >= 0
    assert response["X-Request-ID"]

    log = RequestLog.objects.latest("id")
    assert log.method == "GET"
    assert log.path == "/api/departments/"
    assert log.status_code == 200
    assert log.duration_ms >= 0
    assert log.request_id == response["X-Request-ID"]


def test_middleware_logs_error_responses_and_skips_health(admin_client):
    missing = admin_client.get("/api/instances/999999/")
    assert missing.status_code == 404
    assert RequestLog.objects.filter(
        path="/api/instances/999999/", status_code=404
    ).exists()

    before = RequestLog.objects.count()
    health = admin_client.get("/health/")
    assert health.status_code == 200
    # 健康检查被中间件跳过，不会产生请求日志
    assert RequestLog.objects.count() == before


def test_successful_crud_writes_audit_log(admin_client, admin_user):
    response = admin_client.post(
        "/api/departments/", {"name": "审计部", "code": "audit-dept"}, format="json"
    )
    assert response.status_code == 201
    log = AuditLog.objects.filter(action="create_department").latest("id")
    assert log.object_id == str(response.data["id"])
    assert log.actor_username == admin_user.username
    assert log.metadata["code"] == "audit-dept"


def test_audit_log_api_scoped_for_department_admin(
    dept_admin_client, admin_client, departments, clusters
):
    # 研发部管理员的写操作会生成带 rd 部门的审计日志
    created = dept_admin_client.post(
        "/api/clusters/",
        {
            "name": "审计集群",
            "code": "audit-cluster",
            "department": departments["rd"].id,
            "db_type": "mysql",
        },
        format="json",
    )
    assert created.status_code == 201
    admin_client.post(
        "/api/clusters/",
        {
            "name": "数据审计集群",
            "code": "data-audit-cluster",
            "department": departments["data"].id,
            "db_type": "postgresql",
        },
        format="json",
    )

    response = dept_admin_client.get("/api/audit-logs/?action=create_cluster")
    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["results"][0]["department"] == departments["rd"].id


def test_dashboard_overview_admin_and_operator(
    admin_client, operator_client, clusters, instances, departments
):
    response = admin_client.get("/api/dashboard/overview/")
    assert response.status_code == 200
    assert response.data["counts"]["departments"] == 2
    assert response.data["counts"]["clusters"] == 2
    assert response.data["counts"]["instances"] == 2
    assert response.data["scope"] == "all"

    scoped = operator_client.get("/api/dashboard/overview/")
    assert scoped.status_code == 200
    assert scoped.data["scope"] == "department"
    assert scoped.data["counts"]["departments"] == 1
    assert scoped.data["counts"]["clusters"] == 1
    assert scoped.data["counts"]["instances"] == 1


def test_request_log_api_filters(admin_client):
    admin_client.get("/api/departments/")
    admin_client.post("/api/departments/", {"name": "空"}, format="json")
    response = admin_client.get("/api/request-logs/?method=GET&status_code=200")
    assert response.status_code == 200
    assert response.data["count"] >= 1
    assert all(row["method"] == "GET" for row in response.data["results"])


def test_root_login_page_renders(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.content.decode()
    assert 'id="login-screen"' in html
    assert "让每一个数据库实例" not in html
    assert "demo-account" not in html


def test_api_docs_use_local_sidecar_assets(admin_client):
    response = admin_client.get("/api/docs/")
    assert response.status_code == 200
    html = response.content.decode()
    # drf-spectacular-sidecar 本地静态资源，不依赖外网 CDN
    assert "/static/drf_spectacular_sidecar/" in html
    assert "unpkg.com" not in html
    assert "cdn.jsdelivr.net" not in html


def test_p95_dashboard_handles_no_requests(admin_client):
    response = admin_client.get("/api/dashboard/overview/")
    assert response.status_code == 200
    # 当前这个请求尚未落库（中间件在响应后写日志），此时可能无数据
    assert "requests_24h" in response.data
