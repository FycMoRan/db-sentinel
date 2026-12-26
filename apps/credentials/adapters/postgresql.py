"""PostgreSQL 密码修改适配器。"""

from __future__ import annotations

import contextlib
import re

import psycopg
from django.conf import settings
from psycopg import sql

from apps.credentials.adapters.base import AdapterConfigurationError, DatabasePasswordAdapter

ROLE_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_$.-]{0,63}$")


class PostgreSQLPasswordAdapter(DatabasePasswordAdapter):
    def __init__(self) -> None:
        config = settings.ROTATION_ADMIN_CREDENTIALS.get("postgresql", {})
        self.admin_username = config.get("username", "")
        self.admin_password = config.get("password", "")
        self.admin_dbname = settings.ROTATION_ADMIN_POSTGRESQL_DBNAME

    def _connect(self, host: str, port: int, username: str, password: str, dbname: str):
        return psycopg.connect(
            host=host,
            port=int(port),
            user=username,
            password=password,
            dbname=dbname,
            connect_timeout=3,
            autocommit=True,
        )

    def change_password(
        self,
        host: str,
        port: int,
        username: str,
        new_password: str,
        account_host: str = "%",
    ) -> None:
        if not self.admin_username or not self.admin_password:
            raise AdapterConfigurationError("PostgreSQL 轮换管理账号未配置。")
        if not ROLE_NAME_RE.match(username):
            raise ValueError("非法的 PostgreSQL 角色名。")

        # 用 psycopg.sql.Identifier / Literal 安全拼接 DDL，密码不会被拼进原始 SQL 字符串。
        statement = sql.SQL("ALTER ROLE {} WITH PASSWORD {}").format(
            sql.Identifier(username), sql.Literal(new_password)
        )
        with contextlib.closing(
            self._connect(
                host, port, self.admin_username, self.admin_password, self.admin_dbname
            )
        ) as conn:
            with conn.cursor() as cursor:
                cursor.execute(statement)

    def verify_connection(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        account_host: str = "%",
    ) -> bool:
        try:
            with contextlib.closing(
                self._connect(host, port, username, password, self.admin_dbname)
            ) as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    cursor.fetchone()
            return True
        except psycopg.Error:
            return False
