"""部门、集群、实例 CRUD 测试。"""

from __future__ import annotations

import pytest

from apps.instances.models import DatabaseInstance

pytestmark = pytest.mark.django_db


def test_department_crud_and_protected_delete(admin_client, departments, clusters):
    created = admin_client.post(
        "/api/departments/", {"name": "安全部", "code": "security"}, format="json"
    )
    assert created.status_code == 201
    department_id = created.data["id"]

    updated = admin_client.patch(
        f"/api/departments/{department_id}/",
        {"name": "安全合规部", "description": "安全团队"},
        format="json",
    )
    assert updated.status_code == 200
    assert updated.data["name"] == "安全合规部"

    # 有集群引用的部门受 PROTECT 保护
    protected = admin_client.delete(f"/api/departments/{departments['rd'].id}/")
    assert protected.status_code == 409
    assert "无法删除" in protected.data["detail"]

    deleted = admin_client.delete(f"/api/departments/{department_id}/")
    assert deleted.status_code == 204
    assert admin_client.get(f"/api/departments/{department_id}/").status_code == 404


def test_duplicate_department_code_rejected(admin_client, departments):
    response = admin_client.post(
        "/api/departments/", {"name": "另一个研发部", "code": "rd-test"}, format="json"
    )
    assert response.status_code == 400
    assert "code" in response.data


def test_cluster_crud_and_db_type_protection(admin_client, departments, clusters, instances):
    created = admin_client.post(
        "/api/clusters/",
        {
            "name": "新集群",
            "code": "new-cluster",
            "department": departments["rd"].id,
            "db_type": "mysql",
        },
        format="json",
    )
    assert created.status_code == 201
    cluster_id = created.data["id"]

    # 集群下已有实例后不能直接切换 db_type
    changed = admin_client.patch(
        f"/api/clusters/{clusters['rd_mysql'].id}/",
        {"db_type": "postgresql"},
        format="json",
    )
    assert changed.status_code == 400
    assert "db_type" in changed.data

    # 同部门下重名集群不允许
    duplicate = admin_client.post(
        "/api/clusters/",
        {
            "name": "用户集群",
            "code": "another-cluster",
            "department": departments["rd"].id,
            "db_type": "mysql",
        },
        format="json",
    )
    assert duplicate.status_code == 400

    assert admin_client.delete(f"/api/clusters/{cluster_id}/").status_code == 204


def test_instance_create_filter_update_and_soft_delete(admin_client, clusters, instances):
    new_instance = admin_client.post(
        "/api/instances/",
        {
            "name": "user-db-extra",
            "host": "198.51.100.50",
            "port": 3306,
            "cluster": clusters["rd_mysql"].id,
            "environment": "test",
            "description": "额外实例",
        },
        format="json",
    )
    assert new_instance.status_code == 201
    # 未显式传 db_type 时自动继承集群类型
    assert new_instance.data["db_type"] == "mysql"
    assert new_instance.data["has_credential"] is False
    instance_id = new_instance.data["id"]

    filtered = admin_client.get(
        f"/api/instances/?department={clusters['rd_mysql'].department_id}&environment=test"
    )
    assert filtered.status_code == 200
    assert {row["id"] for row in filtered.data["results"]} == {instance_id}

    updated = admin_client.patch(
        f"/api/instances/{instance_id}/", {"status": "maintenance"}, format="json"
    )
    assert updated.status_code == 200
    assert updated.data["status"] == "maintenance"

    deleted = admin_client.delete(f"/api/instances/{instance_id}/")
    assert deleted.status_code == 204
    assert admin_client.get(f"/api/instances/{instance_id}/").status_code == 404
    row = DatabaseInstance.objects.get(pk=instance_id)
    assert row.is_deleted is True and row.is_active is False

    # 软删除后的实例不参与列表与筛选
    listing = admin_client.get(f"/api/instances/?cluster={clusters['rd_mysql'].id}")
    assert instance_id not in {row["id"] for row in listing.data["results"]}


def test_instance_validation_and_restore(admin_client, clusters, instances):
    # 实例类型必须与集群类型一致
    mismatch = admin_client.post(
        "/api/instances/",
        {
            "name": "bad-type",
            "host": "198.51.100.60",
            "port": 3306,
            "cluster": clusters["rd_mysql"].id,
            "db_type": "postgresql",
        },
        format="json",
    )
    assert mismatch.status_code == 400

    # 同 host+port 不允许重复登记
    duplicate = admin_client.post(
        "/api/instances/",
        {
            "name": "duplicate-host",
            "host": instances["rd"].host,
            "port": instances["rd"].port,
            "cluster": clusters["rd_mysql"].id,
        },
        format="json",
    )
    assert duplicate.status_code == 400

    instance = instances["rd"]
    assert admin_client.delete(f"/api/instances/{instance.id}/").status_code == 204
    restored = admin_client.post(f"/api/instances/{instance.id}/restore/")
    assert restored.status_code == 200
    assert restored.data["is_deleted"] is False
    assert restored.data["is_active"] is True


def test_invalid_instance_host_and_port(admin_client, clusters):
    bad_host = admin_client.post(
        "/api/instances/",
        {
            "name": "bad-host",
            "host": "http://evil.example.com/path",
            "port": 3306,
            "cluster": clusters["rd_mysql"].id,
        },
        format="json",
    )
    assert bad_host.status_code == 400
    assert "host" in bad_host.data

    bad_port = admin_client.post(
        "/api/instances/",
        {
            "name": "bad-port",
            "host": "198.51.100.70",
            "port": 70000,
            "cluster": clusters["rd_mysql"].id,
        },
        format="json",
    )
    assert bad_port.status_code == 400
    assert "port" in bad_port.data
