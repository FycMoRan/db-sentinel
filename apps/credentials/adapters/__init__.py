"""数据库密码修改适配器工厂。"""

from __future__ import annotations

from apps.clusters.models import DatabaseType
from apps.credentials.adapters.base import (
    AdapterConfigurationError,
    DatabasePasswordAdapter,
)
from apps.credentials.adapters.mysql import MySQLPasswordAdapter
from apps.credentials.adapters.postgresql import PostgreSQLPasswordAdapter

_ADAPTERS: dict[str, type[DatabasePasswordAdapter]] = {
    DatabaseType.MYSQL: MySQLPasswordAdapter,
    DatabaseType.POSTGRESQL: PostgreSQLPasswordAdapter,
}


def get_adapter(db_type: str) -> DatabasePasswordAdapter:
    adapter_cls = _ADAPTERS.get(db_type)
    if adapter_cls is None:
        raise ValueError(f"暂不支持的数据库类型: {db_type}")
    return adapter_cls()


def rotation_admin_configured(db_type: str) -> bool:
    from django.conf import settings

    config = settings.ROTATION_ADMIN_CREDENTIALS.get(db_type, {})
    if not config.get("username") or not config.get("password"):
        return False
    if db_type == DatabaseType.POSTGRESQL and not getattr(
        settings, "ROTATION_ADMIN_POSTGRESQL_DBNAME", ""
    ):
        return False
    return True


__all__ = [
    "AdapterConfigurationError",
    "DatabasePasswordAdapter",
    "MySQLPasswordAdapter",
    "PostgreSQLPasswordAdapter",
    "get_adapter",
    "rotation_admin_configured",
]
