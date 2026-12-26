"""自定义校验器：主机名、数据库账号与账号主机。"""

from __future__ import annotations

import ipaddress
import re

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

printable_ascii_re = re.compile(r"^[\x21-\x7e]+$")

validate_account_name = RegexValidator(
    regex=r"^[A-Za-z_][A-Za-z0-9_$.-]{0,63}$",
    message="数据库账号需以字母或下划线开头，仅包含字母、数字、_ $ . -，长度不超过 64 位。",
)

validate_account_host = RegexValidator(
    regex=r"^(%|[A-Za-z0-9_.:%-]{1,255})$",
    message="MySQL 账号主机只能为 %、IP 或主机名，且不能包含空格、引号或反斜杠。",
)


def validate_host(value: str) -> None:
    """允许 IPv4、IPv6 或合法主机名，但拒绝 URL、空格、引号等危险输入。

    校验阶段不做 DNS 解析：DNS 结果易变，真正的解析和网段校验在探测/轮换服务中执行。
    """
    if not isinstance(value, str):
        raise ValidationError("主机地址必须是字符串。")
    host = value.strip()
    if not host:
        raise ValidationError("主机地址不能为空。")
    if host != value or any(ch.isspace() for ch in host):
        raise ValidationError("主机地址不能包含空白字符。")
    if len(host) > 253:
        raise ValidationError("主机地址长度不能超过 253 个字符。")

    try:
        ipaddress.ip_address(host)
        return
    except ValueError:
        pass

    # 主机名：逐标签校验，防止 URL、路径、凭证拼接进入主机字段
    if host.endswith("."):
        raise ValidationError("主机名不能以点号结尾。")
    labels = host.split(".")
    label_re = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
    if not all(label_re.match(label) for label in labels):
        raise ValidationError("主机地址必须是合法的 IPv4、IPv6 或主机名。")
