"""TCP 连通性探测服务。

安全边界：
1. API 只接收已登记实例的 ID，不接受任意 host/port，避免变成内网端口扫描器；
2. 先解析所有地址，再逐个与允许网段比较；连接时使用已校验的 IP，避免 DNS Rebinding；
3. 超时使用 socket timeout，不会无限占用 Web Worker / Celery Worker。
"""

from __future__ import annotations

import ipaddress
import logging
import socket
import time

from django.conf import settings
from django.utils import timezone

from apps.connectivity.models import ConnectivityCheck, ProbeStatus

logger = logging.getLogger("db_sentinel")

MAX_RESOLVED_ADDRESSES = 16


class ProbeTargetNotAllowed(ValueError):
    """目标 IP 不在允许探测的网段内。"""


def _allowed_networks() -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    networks = []
    for raw in settings.PROBE_ALLOWED_NETWORKS:
        try:
            networks.append(ipaddress.ip_network(raw, strict=False))
        except ValueError:
            logger.warning("ignored invalid PROBE_ALLOWED_NETWORKS item: %s", raw)
    return networks


def is_ip_allowed(ip: str) -> bool:
    parsed = ipaddress.ip_address(ip)
    if parsed.is_multicast or parsed.is_unspecified:
        return False
    for network in _allowed_networks():
        if parsed.version == network.version and parsed in network:
            return True
    return False


def resolve_target(host: str) -> str:
    """解析主机名并返回第一个位于允许网段内的 IP。"""
    try:
        infos = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise OSError(f"主机名解析失败: {host}") from exc

    seen: list[str] = []
    for info in infos:
        ip = info[4][0]
        if ip not in seen:
            seen.append(ip)
        if len(seen) >= MAX_RESOLVED_ADDRESSES:
            break
    if not seen:
        raise OSError(f"主机名未解析到任何地址: {host}")

    if not settings.PROBE_RESTRICT_NETWORKS:
        return seen[0]

    for ip in seen:
        try:
            if is_ip_allowed(ip):
                return ip
        except ValueError:
            continue
    raise ProbeTargetNotAllowed("目标地址不在允许探测的网段内，已拒绝探测。")


def _probe_ip(ip: str, port: int, timeout: float) -> dict:
    start = time.perf_counter()
    try:
        with socket.create_connection((ip, int(port)), timeout=timeout):
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            return {"success": True, "latency_ms": latency_ms, "error": ""}
    except TimeoutError:
        return {"success": False, "latency_ms": None, "error": f"TCP 连接超时（{timeout:g}s）。"}
    except ConnectionRefusedError:
        return {"success": False, "latency_ms": None, "error": "TCP 连接被拒绝。"}
    except OSError as exc:
        return {"success": False, "latency_ms": None, "error": str(exc)[:500]}


def evaluate_target(host: str, port: int, timeout: float | None = None) -> dict:
    """执行一次 TCP 握手；返回 success / latency_ms / resolved_ip / error。

    网络策略拒绝会抛出 ProbeTargetNotAllowed，由 API 层或探测记录层决定如何呈现。
    """
    wait = float(timeout if timeout is not None else settings.PROBE_TIMEOUT_SECONDS)
    resolved_ip = resolve_target(host)
    result = _probe_ip(resolved_ip, int(port), wait)
    result["resolved_ip"] = resolved_ip
    return result


def run_connectivity_check(check_id: int) -> dict:
    """执行并落库一条探测记录。重复执行已终结的记录不会重复探测。"""
    check = (
        ConnectivityCheck.objects.select_related("instance")
        .filter(pk=check_id)
        .first()
    )
    if check is None:
        return {"status": "not_found"}
    if check.status != ProbeStatus.PENDING:
        return _check_result(check)

    instance = check.instance
    try:
        result = evaluate_target(instance.host, instance.port)
        check.status = ProbeStatus.SUCCESS if result["success"] else ProbeStatus.FAILED
        check.latency_ms = result["latency_ms"]
        check.resolved_ip = result["resolved_ip"]
        check.error_message = result["error"]
    except ProbeTargetNotAllowed as exc:
        check.status = ProbeStatus.FAILED
        check.error_message = str(exc)
    except Exception as exc:  # noqa: BLE001 - 探测是旁路功能，任何异常都落记录
        logger.warning("connectivity check %s failed unexpectedly: %s", check.pk, exc)
        check.status = ProbeStatus.FAILED
        check.error_message = str(exc)[:500]

    check.finished_at = timezone.now()
    check.save(
        update_fields=[
            "status",
            "latency_ms",
            "resolved_ip",
            "error_message",
            "finished_at",
        ]
    )
    return _check_result(check)


def _check_result(check: ConnectivityCheck) -> dict:
    return {
        "check_id": check.pk,
        "instance_id": check.instance_id,
        "host": check.instance.host,
        "port": check.instance.port,
        "status": check.status,
        "latency_ms": check.latency_ms,
        "resolved_ip": check.resolved_ip,
        "error_message": check.error_message,
        "started_at": check.started_at.isoformat() if check.started_at else None,
        "finished_at": check.finished_at.isoformat() if check.finished_at else None,
        "task_id": check.task_id,
    }
