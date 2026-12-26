"""分布式锁。

生产环境使用 Redis：SET key token NX PX ttl 获取，Lua 脚本比较 token 后释放，
避免误删其他 Worker 持有的锁。开发和测试环境可切换到进程内 LocalLock。
"""

from __future__ import annotations

import logging
import secrets
import threading
import time
from importlib import import_module

from django.conf import settings

logger = logging.getLogger("db_sentinel")


class BaseLock:
    def acquire(self) -> bool:
        raise NotImplementedError

    def release(self) -> None:
        raise NotImplementedError

    def __enter__(self) -> BaseLock:
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.release()


class RedisLock(BaseLock):
    """基于 Redis SET NX PX + Lua compare-and-delete 的分布式锁。"""

    def __init__(self, name: str, ttl: int = 120):
        self.key = f"db-sentinel:lock:{name}"
        self.ttl = max(1, int(ttl))
        self.token = secrets.token_hex(16)
        self._acquired = False
        self._client = None

    def _get_client(self):
        if self._client is None:
            import redis

            self._client = redis.Redis.from_url(
                settings.REDIS_URL,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
        return self._client

    def acquire(self) -> bool:
        import redis

        try:
            self._acquired = bool(
                self._get_client().set(self.key, self.token, nx=True, px=self.ttl * 1000)
            )
        except redis.RedisError:
            logger.exception("failed to acquire redis lock %s", self.key)
            self._acquired = False
        return self._acquired

    def release(self) -> None:
        if not self._acquired:
            return
        self._acquired = False
        import redis

        script = """
        if redis.call('get', KEYS[1]) == ARGV[1] then
            return redis.call('del', KEYS[1])
        end
        return 0
        """
        try:
            self._get_client().eval(script, 1, self.key, self.token)
        except redis.RedisError:
            logger.exception("failed to release redis lock %s", self.key)


class LocalLock(BaseLock):
    """进程内锁，仅用于单进程开发/自动化测试。"""

    _registry: dict[str, tuple[str, float]] = {}
    _guard = threading.Lock()

    def __init__(self, name: str, ttl: int = 120):
        self.name = name
        self.ttl = max(1, int(ttl))
        self.token = secrets.token_hex(16)
        self._acquired = False

    def acquire(self) -> bool:
        now = time.monotonic()
        with self._guard:
            current = self._registry.get(self.name)
            if current and current[1] > now:
                return False
            self._registry[self.name] = (self.token, now + self.ttl)
            self._acquired = True
            return True

    def release(self) -> None:
        with self._guard:
            current = self._registry.get(self.name)
            if current and current[0] == self.token:
                self._registry.pop(self.name, None)
            self._acquired = False


def get_lock(name: str, ttl: int | None = None) -> BaseLock:
    """根据配置实例化锁，调用方负责 acquire/release。"""
    backend = settings.ROTATION_LOCK_BACKEND
    module_path, _, class_name = backend.rpartition(".")
    lock_cls = getattr(import_module(module_path), class_name)
    lock_ttl = ttl if ttl is not None else settings.ROTATION_LOCK_TTL_SECONDS
    return lock_cls(name=name, ttl=lock_ttl)
