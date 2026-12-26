"""认证与角色权限测试。"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.authtoken.models import Token

from apps.accounts.models import User, UserRole
from apps.clusters.models import Cluster, DatabaseType

pytestmark = pytest.mark.django_db


def test_login_me_logout(api_client, admin_user):
    response = api_client.post(
        "/api/auth/login/",
        {"username": admin_user.username, "password": "AdminPass@123456"},
        format="json",
    )
    assert response.status_code == 200
    token = response.data["token"]
    assert response.data["user"]["username"] == admin_user.username
    assert response.data["user"]["role"] == UserRole.ADMIN

    api_client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    me = api_client.get("/api/auth/me/")
    assert me.status_code == 200
    assert me.data["username"] == admin_user.username

    logout = api_client.post("/api/auth/logout/")
    assert logout.status_code == 204
    assert api_client.get("/api/auth/me/").status_code == 401


def test_expired_token_is_rejected_and_reissued(api_client, admin_user, settings):
    settings.AUTH_TOKEN_TTL_HOURS = 1
    login = api_client.post(
        "/api/auth/login/",
        {"username": admin_user.username, "password": "AdminPass@123456"},
        format="json",
    )
    assert login.status_code == 200
    assert login.data["expires_at"] is not None
    old_token = login.data["token"]

    Token.objects.filter(key=old_token).update(created=timezone.now() - timedelta(hours=2))
    api_client.credentials(HTTP_AUTHORIZATION=f"Token {old_token}")
    denied = api_client.get("/api/auth/me/")
    assert denied.status_code == 401
    assert "过期" in denied.data["detail"]
    assert not Token.objects.filter(key=old_token).exists()

    # 过期 Token 不会阻止重新登录；登录接口不启用 Token 认证，会签发新 Token
    relogin = api_client.post(
        "/api/auth/login/",
        {"username": admin_user.username, "password": "AdminPass@123456"},
        format="json",
    )
    assert relogin.status_code == 200
    assert relogin.data["token"] != old_token
    assert Token.objects.filter(user=admin_user).count() == 1


def test_login_failure_and_unauthenticated_access(api_client, admin_user):
    bad = api_client.post(
        "/api/auth/login/",
        {"username": admin_user.username, "password": "wrong-password"},
        format="json",
    )
    assert bad.status_code == 400

    unauth = api_client.get("/api/departments/")
    assert unauth.status_code == 401


def test_admin_can_create_department_but_dept_admin_cannot(admin_client, dept_admin_client):
    ok = admin_client.post(
        "/api/departments/", {"name": "安全部", "code": "security"}, format="json"
    )
    assert ok.status_code == 201
    assert ok.data["code"] == "security"

    forbidden = dept_admin_client.post(
        "/api/departments/", {"name": "测试部", "code": "qa"}, format="json"
    )
    assert forbidden.status_code == 403


def test_operator_only_sees_own_department_and_cannot_write(
    operator_client, departments, clusters
):
    response = operator_client.get("/api/departments/")
    assert response.status_code == 200
    ids = {row["id"] for row in response.data["results"]}
    assert ids == {departments["rd"].id}

    response = operator_client.post(
        "/api/clusters/",
        {
            "name": "非法集群",
            "code": "illegal-cluster",
            "department": departments["rd"].id,
            "db_type": DatabaseType.MYSQL,
        },
        format="json",
    )
    assert response.status_code == 403


def test_dept_admin_creates_cluster_in_own_department_only(
    dept_admin_client, departments
):
    payload = {
        "name": "订单集群",
        "code": "order-cluster",
        "department": departments["rd"].id,
        "db_type": DatabaseType.MYSQL,
    }
    ok = dept_admin_client.post("/api/clusters/", payload, format="json")
    assert ok.status_code == 201
    assert ok.data["department"] == departments["rd"].id

    forbidden = dept_admin_client.post(
        "/api/clusters/",
        {**payload, "name": "越权集群", "code": "other-cluster", "department": departments["data"].id},
        format="json",
    )
    assert forbidden.status_code == 403


def test_admin_updates_own_department_but_dept_admin_cannot_touch_other(
    dept_admin_client, admin_client, departments
):
    own = dept_admin_client.patch(
        f"/api/departments/{departments['rd'].id}/",
        {"description": "研发部（更新）"},
        format="json",
    )
    assert own.status_code == 200
    other = dept_admin_client.patch(
        f"/api/departments/{departments['data'].id}/",
        {"description": "越权修改"},
        format="json",
    )
    assert other.status_code in (403, 404)


def test_superuser_created_by_manager_has_admin_role(db):
    user = User.objects.create_user(
        username="manual_super",
        password="AdminPass@123456",
        is_superuser=True,
        is_staff=True,
    )
    assert user.is_platform_admin
    assert Cluster.objects.count() == 0
