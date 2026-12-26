"""TCP 连通性探测测试。"""

from __future__ import annotations

import socket

import pytest

from apps.connectivity.models import ConnectivityCheck, ProbeStatus
from apps.connectivity.services import is_ip_allowed, run_connectivity_check
from apps.connectivity.tasks import scheduled_connectivity_checks
from apps.instances.models import DatabaseInstance

pytestmark = pytest.mark.django_db


def _listening_socket():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(5)
    return server, server.getsockname()[1]


def test_probe_success_and_failure_are_recorded(operator_client, instances):
    server, port = _listening_socket()
    try:
        DatabaseInstance.objects.filter(pk=instances["rd"].pk).update(
            host="127.0.0.1", port=port
        )
        response = operator_client.post(
            f"/api/instances/{instances['rd'].pk}/connectivity-check/"
        )
        assert response.status_code == 200
        assert response.data["status"] == ProbeStatus.SUCCESS
        assert response.data["latency_ms"] is not None
        assert response.data["resolved_ip"] == "127.0.0.1"

        check = ConnectivityCheck.objects.get(pk=response.data["id"])
        assert check.status == ProbeStatus.SUCCESS
        assert check.finished_at is not None
    finally:
        server.close()

    # 关闭后的端口应记录失败
    response = operator_client.post(
        f"/api/instances/{instances['rd'].pk}/connectivity-check/"
    )
    assert response.status_code == 200
    assert response.data["status"] == ProbeStatus.FAILED
    assert response.data["latency_ms"] is None
    assert response.data["error_message"]


def test_probe_rejects_public_target_without_connecting(
    admin_client, instances, monkeypatch
):
    DatabaseInstance.objects.filter(pk=instances["rd"].pk).update(host="8.8.8.8")
    called = []
    monkeypatch.setattr(
        "apps.connectivity.services.socket.create_connection",
        lambda *args, **kwargs: called.append(True),
    )
    response = admin_client.post(
        f"/api/instances/{instances['rd'].pk}/connectivity-check/"
    )
    assert response.status_code == 200
    assert response.data["status"] == ProbeStatus.FAILED
    assert "网段" in response.data["error_message"]
    assert called == []


def test_is_ip_allowed():
    assert is_ip_allowed("127.0.0.1") is True
    assert is_ip_allowed("10.1.2.3") is True
    assert is_ip_allowed("192.168.1.10") is True
    assert is_ip_allowed("8.8.8.8") is False
    assert is_ip_allowed("0.0.0.0") is False


def test_async_probe_uses_celery_task(admin_client, instances):
    server, port = _listening_socket()
    try:
        DatabaseInstance.objects.filter(pk=instances["rd"].pk).update(
            host="127.0.0.1", port=port
        )
        response = admin_client.post(
            f"/api/instances/{instances['rd'].pk}/connectivity-check/?async=1"
        )
        assert response.status_code == 202
        check = ConnectivityCheck.objects.get(pk=response.data["id"])
        # EAGER 模式下任务已同步执行完成
        assert check.status == ProbeStatus.SUCCESS
        assert check.task_id
    finally:
        server.close()


def test_scheduled_probe_task_creates_history(instances):
    result = scheduled_connectivity_checks()
    assert result["dispatched"] == 2
    assert ConnectivityCheck.objects.filter(trigger_type="scheduled").count() == 2
    assert ConnectivityCheck.objects.filter(status=ProbeStatus.PENDING).count() == 0


def test_service_does_not_repeat_finished_check(instances, monkeypatch):
    check = ConnectivityCheck.objects.create(instance=instances["rd"], status=ProbeStatus.SUCCESS)
    called = []
    monkeypatch.setattr(
        "apps.connectivity.services.evaluate_target",
        lambda *args, **kwargs: called.append(True),
    )
    result = run_connectivity_check(check.pk)
    assert result["status"] == ProbeStatus.SUCCESS
    assert called == []
