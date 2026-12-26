#!/usr/bin/env python
"""对已启动的 DB Sentinel 执行一次端到端冒烟验证。

用法：
    uv run python scripts/smoke_test.py
    uv run python scripts/smoke_test.py --base-url http://127.0.0.1:8110
    uv run python scripts/smoke_test.py --rotate        # 会真实修改目标库密码

默认账号优先取环境变量 SMOKE_USERNAME / SMOKE_PASSWORD，否则读取本地 .env 中的
SEED_ADMIN_USERNAME / SEED_ADMIN_PASSWORD。
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

try:
    import requests
except ImportError:  # pragma: no cover
    print("需要 requests：uv sync 后重试。")
    raise SystemExit(2) from None

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class SmokeError(RuntimeError):
    pass


class Client:
    def __init__(self, base_url: str, timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

    def request(self, method: str, path: str, **kwargs):
        response = self.session.request(
            method, f"{self.base_url}{path}", timeout=self.timeout, **kwargs
        )
        if response.status_code >= 400:
            try:
                detail = response.json()
            except ValueError:
                detail = response.text[:300]
            raise SmokeError(f"{method} {path} -> HTTP {response.status_code}: {detail}")
        return response

    def login(self, username: str, password: str) -> dict:
        response = self.request(
            "POST",
            "/api/auth/login/",
            json={"username": username, "password": password},
        )
        payload = response.json()
        self.session.headers["Authorization"] = f"Token {payload['token']}"
        return payload["user"]

    def get(self, path: str):
        return self.request("GET", path).json()

    def post(self, path: str, payload=None):
        return self.request("POST", path, json=payload).json()


def wait_rotation(client: Client, credential_id: int, old_version: int, timeout: float = 60):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = client.get(f"/api/credentials/{credential_id}/")
        if last["version"] == old_version + 1 and last["status"] == "active":
            return last
        if last["status"] == "reconciliation_required":
            raise SmokeError(
                f"凭证 {credential_id} 进入待人工核对：{last.get('last_error') or ''}"
            )
        time.sleep(1)
    raise SmokeError(f"等待凭证 {credential_id} 轮换超时，最后状态：{last}")


def main() -> int:
    parser = argparse.ArgumentParser(description="DB Sentinel 端到端冒烟验证")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("SMOKE_BASE_URL", "http://127.0.0.1:8110"),
    )
    parser.add_argument(
        "--username",
        default=os.environ.get("SMOKE_USERNAME")
        or os.environ.get("SEED_ADMIN_USERNAME", "admin"),
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("SMOKE_PASSWORD")
        or os.environ.get("SEED_ADMIN_PASSWORD", ""),
    )
    parser.add_argument(
        "--rotate",
        action="store_true",
        help="提交异步轮换并等待 Celery Worker 完成（会真实修改目标库密码）",
    )
    args = parser.parse_args()

    try:
        client = Client(args.base_url)

        health = client.get("/health/")
        print(f"[1/6] health: {health['status']} checks={health['checks']}")
        if health["checks"]["database"] != "ok":
            raise SmokeError("数据库健康检查失败。")

        user = client.login(args.username, args.password)
        print(f"[2/6] login: {user['username']} ({user['role']})")

        departments = client.get("/api/departments/?page_size=100")
        clusters = client.get("/api/clusters/?page_size=100")
        instances = client.get("/api/instances/?page_size=100")
        print(
            "[3/6] assets: "
            f"departments={departments['count']} clusters={clusters['count']} "
            f"instances={instances['count']}"
        )

        credentialed = [row for row in instances["results"] if row.get("has_credential")]
        if not credentialed:
            raise SmokeError("没有可探测的已登记凭证实例。")
        for instance in credentialed:
            result = client.post(f"/api/instances/{instance['id']}/connectivity-check/")
            print(
                f"[4/6] tcp probe {instance['name']} ({instance['host']}:{instance['port']}): "
                f"{result['status']} latency_ms={result['latency_ms']}"
            )
            if result["status"] != "success":
                raise SmokeError(f"实例 {instance['name']} TCP 探测失败：{result['error_message']}")

        if args.rotate:
            credentials = client.get("/api/credentials/?page_size=100")["results"]
            for credential in credentials:
                old_version = credential["version"]
                task = client.post(f"/api/credentials/{credential['id']}/rotate/")
                print(
                    f"[5/6] rotate enqueued: {credential['instance_name']} "
                    f"task_id={task.get('task_id')}"
                )
                current = wait_rotation(client, credential["id"], old_version)
                print(
                    f"      rotation done: {credential['instance_name']} "
                    f"v{current['version']} status={current['status']}"
                )
        else:
            credentials = client.get("/api/credentials/?page_size=100")
            print(f"[5/6] credentials: {credentials['count']} (use --rotate to exercise rotation)")

        stats = client.get("/api/statistics/?page_size=100")
        logs = client.get("/api/request-logs/?page_size=5")
        overview = client.get("/api/dashboard/overview/")
        print(
            f"[6/6] statistics={stats['count']} request_logs={logs['count']} "
            f"requests_24h={overview['requests_24h']['total']} "
            f"e2e_avg_ms={overview['requests_24h']['average_ms']}"
        )
        print("SMOKE TEST PASSED")
        return 0
    except (SmokeError, requests.RequestException) as exc:
        print(f"SMOKE TEST FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
