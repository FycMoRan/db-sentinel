"""数据库密码修改适配器接口。

平台与目标数据库之间不是同一个事务管理器，密码修改必须通过各数据库
自己的管理协议完成。适配器把“不同数据库如何改密码”封装在独立模块中。
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class AdapterConfigurationError(RuntimeError):
    """轮换管理账号未配置；此类错误发生在执行 ALTER 之前，可安全重试。"""


class DatabasePasswordAdapter(ABC):
    @abstractmethod
    def change_password(
        self,
        host: str,
        port: int,
        username: str,
        new_password: str,
        account_host: str = "%",
    ) -> None:
        """在目标数据库执行改密操作。"""

    @abstractmethod
    def verify_connection(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        account_host: str = "%",
    ) -> bool:
        """用指定账号密码重新连接目标数据库，验证密码是否生效。"""
