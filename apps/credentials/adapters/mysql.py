"""MySQL 密码修改适配器。

使用高权限管理账号连接目标 MySQL，再执行 ALTER USER。
管理账号来自环境变量，与平台中登记的“被轮换账号”完全分离。
"""

from __future__ import annotations

import contextlib
import re

import pymysql
from django.conf import settings
from pymysql.converters import escape_string

from apps.credentials.adapters.base import AdapterConfigurationError, DatabasePasswordAdapter

ACCOUNT_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_$.-]{0,63}$")
ACCOUNT_HOST_RE = re.compile(r"^(%|[A-Za-z0-9_.:%-]{1,255})$")


class MySQLPasswordAdapter(DatabasePasswordAdapter):
    def __init__(self) -> None:
        config = settings.ROTATION_ADMIN_CREDENTIALS.get("mysql", {})
        self.admin_username = config.get("username", "")
        self.admin_password = config.get("password", "")

    def _connect(self, host: str, port: int, username: str, password: str):
        return pymysql.connect(
            host=host,
            port=int(port),
            user=username,
            password=password,
            charset="utf8mb4",
            connect_timeout=3,
            read_timeout=8,
            write_timeout=8,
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
            raise AdapterConfigurationError("MySQL 轮换管理账号未配置。")
        if not ACCOUNT_NAME_RE.match(username):
            raise ValueError("非法的 MySQL 账号名。")
        if not ACCOUNT_HOST_RE.match(account_host):
            raise ValueError("非法的 MySQL 账号主机。")

        # 使用驱动提供的转义函数，避免把 SQL 特殊字符带进标识符/字面量。
        user_literal = f"'{escape_string(username)}'"
        host_literal = f"'{escape_string(account_host)}'"
        password_literal = f"'{escape_string(new_password)}'"
        statement = f"ALTER USER {user_literal}@{host_literal} IDENTIFIED BY {password_literal}"

        with contextlib.closing(
            self._connect(host, port, self.admin_username, self.admin_password)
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
            with contextlib.closing(self._connect(host, port, username, password)) as conn:
                conn.ping(reconnect=False)
            return True
        except pymysql.MySQLError:
            return False
