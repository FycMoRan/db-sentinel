"""Fernet 主密钥轮换后的凭证密文重加密命令。

推荐运维流程：
    1. 保留旧密钥，把新密钥写入 CREDENTIAL_ENCRYPTION_KEY；
    2. 旧密钥写入 CREDENTIAL_ENCRYPTION_OLD_KEYS（逗号分隔）；
    3. 重启/滚动更新所有 Web 与 Worker，使所有进程都能同时解密新旧密文；
    4. python manage.py reencrypt_credentials --dry-run 检查；
    5. python manage.py reencrypt_credentials 执行迁移；
    6. 再次运行确认“旧密钥密文 0 条”，然后从环境变量中移除旧密钥。

写回时使用 CAS（WHERE encrypted_password = 旧值），避免与正在进行的密码轮换
发生“后写覆盖先写”的竞态；并发变化会被统计为 skipped，重新运行即可补齐。
"""

from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.credentials.encryption import CredentialDecryptionError, CredentialEncryptor
from apps.credentials.models import InstanceCredential


class Command(BaseCommand):
    help = "用当前主密钥（及已配置的旧密钥）重加密实例凭证密文，支持 --dry-run。"

    def add_arguments(self, parser):
        parser.add_argument(
            "--batch-size",
            type=int,
            default=200,
            help="数据库迭代读取批大小（默认 200）。",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="只检查密钥与密文可解密性并统计，不修改数据库。",
        )

    def handle(self, *args, **options):
        batch_size = max(1, int(options["batch_size"]))
        dry_run = bool(options["dry_run"])

        try:
            encryptor = CredentialEncryptor()
        except Exception as exc:  # noqa: BLE001
            raise CommandError(str(exc)) from exc

        queryset = InstanceCredential.objects.all().order_by("pk")
        total = 0
        primary_rows = 0
        legacy_rows = 0
        undecryptable: list[int] = []

        # 预检查：任何一条都无法解密时，不修改任何数据，避免半迁移状态。
        for credential in queryset.iterator(chunk_size=batch_size):
            total += 1
            try:
                encryptor.decrypt(credential.encrypted_password)
            except CredentialDecryptionError:
                undecryptable.append(credential.pk)
                continue
            if encryptor.decrypt_with_primary(credential.encrypted_password) is not None:
                primary_rows += 1
            else:
                legacy_rows += 1

        if undecryptable:
            preview = ", ".join(f"#{pk}" for pk in undecryptable[:10])
            raise CommandError(
                f"{len(undecryptable)}/{total} 条凭证无法用当前主密钥或旧密钥解密"
                f"（示例：{preview}）。请检查 CREDENTIAL_ENCRYPTION_KEY 与 "
                "CREDENTIAL_ENCRYPTION_OLD_KEYS；本次未修改任何数据。"
            )

        self.stdout.write(
            f"扫描凭证 {total} 条：主密钥可解密 {primary_rows} 条，"
            f"旧密钥可解密 {legacy_rows} 条。"
        )
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"dry-run：预计需要重新加密 {legacy_rows} 条，当前未修改数据库。"
                )
            )
            return
        if legacy_rows == 0:
            self.stdout.write(self.style.SUCCESS("所有凭证明文已由当前主密钥加密，无需迁移。"))
            return

        reencrypted = 0
        skipped = 0
        for credential in queryset.iterator(chunk_size=batch_size):
            # 已是主密钥密文：无需写回；CAS 处理并发轮换
            if encryptor.decrypt_with_primary(credential.encrypted_password) is not None:
                continue
            try:
                plaintext = encryptor.decrypt(credential.encrypted_password)
            except CredentialDecryptionError as exc:
                raise CommandError(
                    f"凭证 #{credential.pk} 在迁移过程中无法解密，已重新加密 {reencrypted} 条；"
                    "请停止服务检查密钥配置后重试。"
                ) from exc
            new_ciphertext = encryptor.encrypt(plaintext)
            updated = InstanceCredential.objects.filter(
                pk=credential.pk,
                encrypted_password=credential.encrypted_password,
            ).update(encrypted_password=new_ciphertext, updated_at=timezone.now())
            if updated:
                reencrypted += 1
            else:
                skipped += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"重加密完成：updated={reencrypted}, skipped_concurrent_change={skipped}。"
            )
        )
        if skipped:
            self.stdout.write(
                self.style.WARNING("存在并发变化（例如同时发生了密码轮换），请再次运行本命令补齐。")
            )
