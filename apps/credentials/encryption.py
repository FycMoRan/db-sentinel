"""凭证加密与安全密码生成。

- 加密算法：Fernet（AES-128-CBC + HMAC-SHA256 的认证加密方案）。
- 主密钥来源：环境变量 CREDENTIAL_ENCRYPTION_KEY，绝不写入数据库。
- 密钥轮换：CREDENTIAL_ENCRYPTION_OLD_KEYS 中的旧密钥仅用于解密旧密文；
  新密文始终使用主密钥加密。配合 ``manage.py reencrypt_credentials``
  可将历史密文逐步迁移到新主密钥。
- 密码生成：secrets.choice，适合安全敏感场景，优于 random。
"""

from __future__ import annotations

import secrets
import string
from collections.abc import Iterable

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

LOWERCASE = string.ascii_lowercase
UPPERCASE = string.ascii_uppercase
DIGITS = string.digits
SPECIALS = "!@#$%^&*()-_=+"

PASSWORD_ALPHABET = LOWERCASE + UPPERCASE + DIGITS + SPECIALS


def _normalize_old_keys(old_keys: Iterable[str | bytes] | str | None) -> list[str | bytes]:
    if old_keys is None:
        return []
    if isinstance(old_keys, (str, bytes)):
        raw = old_keys.decode() if isinstance(old_keys, bytes) else old_keys
        return [item.strip() for item in raw.split(",") if item.strip()]
    return [item for item in old_keys if item]


class CredentialEncryptor:
    """封装 Fernet 加解密，支持主密钥 + 多旧密钥（仅解密）的平滑轮换。"""

    def __init__(
        self,
        key: str | bytes | None = None,
        old_keys: Iterable[str | bytes] | str | None = None,
    ):
        raw_key = key if key is not None else settings.CREDENTIAL_ENCRYPTION_KEY
        if old_keys is None:
            # 只有使用 settings 主密钥时才自动加载旧密钥；显式传入 key 时默认为无旧密钥。
            old_keys = (
                getattr(settings, "CREDENTIAL_ENCRYPTION_OLD_KEYS", []) if key is None else []
            )

        self._primary = self._build_cipher(raw_key, "CREDENTIAL_ENCRYPTION_KEY")
        self._ciphers = [self._primary]
        for index, legacy in enumerate(_normalize_old_keys(old_keys), start=1):
            self._ciphers.append(
                self._build_cipher(legacy, f"CREDENTIAL_ENCRYPTION_OLD_KEYS[{index}]")
            )

    @staticmethod
    def _build_cipher(raw_key: str | bytes | None, label: str) -> Fernet:
        if not raw_key:
            raise ImproperlyConfigured(f"{label} 未配置，无法加解密数据库实例凭证。")
        try:
            key_bytes = raw_key.encode() if isinstance(raw_key, str) else raw_key
            return Fernet(key_bytes)
        except (ValueError, TypeError) as exc:
            raise ImproperlyConfigured(
                f"{label} 必须是 32 字节的 urlsafe-base64 Fernet key。"
            ) from exc

    def encrypt(self, password: str) -> str:
        """始终使用当前主密钥加密新密文。"""
        return self._primary.encrypt(password.encode("utf-8")).decode("ascii")

    def decrypt(self, encrypted_password: str) -> str:
        """按主密钥 -> 旧密钥顺序尝试解密，兼容密钥轮换过渡期。"""
        try:
            token = encrypted_password.encode("ascii")
        except (AttributeError, UnicodeEncodeError) as exc:
            raise CredentialDecryptionError("凭证密文格式损坏（非 ASCII）。") from exc
        for cipher in self._ciphers:
            try:
                return cipher.decrypt(token).decode("utf-8")
            except (InvalidToken, ValueError, UnicodeDecodeError):
                continue
        raise CredentialDecryptionError(
            "凭证解密失败：密文损坏，或当前主密钥与已配置的旧密钥均不匹配。"
        )

    def decrypt_with_primary(self, encrypted_password: str) -> str | None:
        """仅用主密钥解密；成功说明该密文已迁移到当前主密钥，否则返回 None。"""
        try:
            return self._primary.decrypt(encrypted_password.encode("ascii")).decode("utf-8")
        except (InvalidToken, ValueError, UnicodeDecodeError, UnicodeEncodeError):
            return None


class CredentialDecryptionError(RuntimeError):
    pass


def generate_password(length: int = 32) -> str:
    """生成同时包含大小写字母、数字、特殊字符的高强度随机密码。"""
    if length < 12:
        raise ValueError("数据库密码长度不能少于 12 位。")
    required = [
        secrets.choice(LOWERCASE),
        secrets.choice(UPPERCASE),
        secrets.choice(DIGITS),
        secrets.choice(SPECIALS),
    ]
    remainder = [secrets.choice(PASSWORD_ALPHABET) for _ in range(length - len(required))]
    chars = required + remainder
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)
