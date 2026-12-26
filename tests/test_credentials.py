"""凭证加密与密码轮换测试。"""

from __future__ import annotations

from datetime import timedelta
from io import StringIO

import pytest
from cryptography.fernet import Fernet
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from apps.credentials.adapters.base import DatabasePasswordAdapter
from apps.credentials.encryption import (
    CredentialDecryptionError,
    CredentialEncryptor,
    generate_password,
)
from apps.credentials.models import (
    CredentialRotationLog,
    CredentialStatus,
    InstanceCredential,
    RotationStatus,
    RotationTrigger,
)
from apps.credentials.rotation import (
    current_rotation_window,
    provision_credential,
    reconcile_credential,
    rotate_credential,
)
from apps.credentials.tasks import rotate_all_passwords, rotate_due_passwords
from common.locks import LocalLock

pytestmark = pytest.mark.django_db


class FakeAdapter(DatabasePasswordAdapter):
    def __init__(self):
        self.passwords = {}
        self.change_error = None
        self.verify_result = True
        self.change_calls = 0

    def change_password(
        self,
        host,
        port,
        username,
        new_password,
        account_host="%",
    ):
        self.change_calls += 1
        if self.change_error:
            raise self.change_error
        self.passwords[username] = new_password

    def verify_connection(
        self,
        host,
        port,
        username,
        password,
        account_host="%",
    ):
        if not self.verify_result:
            return False
        return self.passwords.get(username) == password


@pytest.fixture
def fake_adapter(monkeypatch):
    adapter = FakeAdapter()
    monkeypatch.setattr("apps.credentials.rotation.get_adapter", lambda db_type: adapter)
    return adapter


@pytest.fixture
def credential(instances):
    return provision_credential(
        instance=instances["rd"],
        username="app_user",
        password="InitialPass@123456",
    )


def test_password_generator_and_encryption_roundtrip():
    password = generate_password(32)
    assert len(password) == 32
    assert any(ch.islower() for ch in password)
    assert any(ch.isupper() for ch in password)
    assert any(ch.isdigit() for ch in password)
    assert any(ch in "!@#$%^&*()-_=+" for ch in password)

    key = Fernet.generate_key().decode()
    enc = CredentialEncryptor(key)
    ciphertext = enc.encrypt(password)
    assert ciphertext != password
    assert password not in ciphertext
    assert enc.decrypt(ciphertext) == password


def test_provision_stores_only_ciphertext(credential):
    row = InstanceCredential.objects.get(pk=credential.pk)
    assert row.encrypted_password != "InitialPass@123456"
    assert "InitialPass@123456" not in row.encrypted_password
    assert CredentialEncryptor().decrypt(row.encrypted_password) == "InitialPass@123456"
    assert row.version == 1
    assert row.status == CredentialStatus.ACTIVE


def test_credential_api_never_returns_password(admin_client, instances, admin_user):
    response = admin_client.post(
        "/api/credentials/",
        {
            "instance": instances["rd"].id,
            "username": "app_user",
            "password": "ApiSecret@123456",
        },
        format="json",
    )
    assert response.status_code == 201
    assert "password" not in response.data
    assert "encrypted_password" not in response.data
    assert "ApiSecret@123456" not in str(response.data)
    row = InstanceCredential.objects.get(instance=instances["rd"])
    assert row.encrypted_password != "ApiSecret@123456"
    assert CredentialEncryptor().decrypt(row.encrypted_password) == "ApiSecret@123456"

    # 同一实例不允许重复登记；API 不提供修改密码的 PUT/PATCH
    duplicate = admin_client.post(
        "/api/credentials/",
        {
            "instance": instances["rd"].id,
            "username": "another",
            "password": "AnotherSecret@123456",
        },
        format="json",
    )
    assert duplicate.status_code == 400
    assert admin_client.patch(
        f"/api/credentials/{row.pk}/", {"username": "x"}, format="json"
    ).status_code == 405


def test_credential_list_permissions(operator_client, dept_admin_client, credential, departments):
    assert operator_client.get("/api/credentials/").status_code == 403
    response = dept_admin_client.get("/api/credentials/")
    assert response.status_code == 200
    assert "encrypted_password" not in response.data["results"][0]
    assert response.data["results"][0]["id"] == credential.pk


def test_rotation_success_encrypts_new_password(fake_adapter, credential, admin_user):
    old_ciphertext = credential.encrypted_password
    result = rotate_credential(
        credential.pk, trigger_type=RotationTrigger.MANUAL, triggered_by=admin_user
    )
    assert result["status"] == RotationStatus.SUCCESS
    assert result["new_version"] == 2
    credential.refresh_from_db()
    assert credential.version == 2
    assert credential.status == CredentialStatus.ACTIVE
    assert credential.encrypted_password != old_ciphertext
    new_password = CredentialEncryptor().decrypt(credential.encrypted_password)
    assert new_password != "InitialPass@123456"
    assert fake_adapter.passwords["app_user"] == new_password
    assert credential.next_rotation_at is not None
    assert credential.rotated_at is not None

    log = CredentialRotationLog.objects.get(instance=credential.instance)
    assert log.status == RotationStatus.SUCCESS
    assert log.old_version == 1
    assert log.new_version == 2
    assert log.triggered_by_id == admin_user.pk
    assert new_password not in (log.error_message or "")


def test_rotation_api_sync_and_async(admin_client, credential, fake_adapter):
    response = admin_client.post(f"/api/credentials/{credential.pk}/rotate/?sync=1")
    assert response.status_code == 200
    assert response.data["result"]["status"] == "success"
    assert response.data["credential"]["version"] == 2

    # 默认异步提交；测试环境 task_always_eager，所以刷新后应已完成
    response = admin_client.post(f"/api/credentials/{credential.pk}/rotate/")
    assert response.status_code == 202
    assert response.data["status"] == "submitted"
    credential.refresh_from_db()
    assert credential.version == 3
    assert fake_adapter.change_calls >= 2


def test_rotation_pre_execution_failure_marks_failed(fake_adapter, credential):
    fake_adapter.change_error = OSError("Connection refused")
    result = rotate_credential(credential.pk)
    assert result["status"] == CredentialStatus.FAILED
    credential.refresh_from_db()
    assert credential.status == CredentialStatus.FAILED
    assert credential.version == 1
    assert "Connection refused" in credential.last_error
    assert CredentialRotationLog.objects.filter(status=RotationStatus.FAILED).exists()
    # 失败状态可在下一个窗口重试
    fake_adapter.change_error = None
    result = rotate_credential(credential.pk)
    assert result["status"] == RotationStatus.SUCCESS


def test_verification_failure_requires_reconciliation(fake_adapter, credential):
    fake_adapter.verify_result = False
    result = rotate_credential(credential.pk)
    assert result["status"] == CredentialStatus.RECONCILIATION_REQUIRED
    credential.refresh_from_db()
    assert credential.status == CredentialStatus.RECONCILIATION_REQUIRED
    assert credential.version == 1
    # 待核对状态阻止再次盲目轮换
    blocked = rotate_credential(credential.pk)
    assert blocked["status"] == "blocked"
    assert fake_adapter.change_calls == 1

    fake_adapter.verify_result = True
    actual_password = fake_adapter.passwords["app_user"]
    result = reconcile_credential(credential.pk, actual_password)
    assert result["status"] == "success"
    credential.refresh_from_db()
    assert credential.status == CredentialStatus.ACTIVE
    assert credential.version == 2
    assert CredentialEncryptor().decrypt(credential.encrypted_password) == actual_password
    assert CredentialRotationLog.objects.filter(status=RotationStatus.RECONCILED).exists()


def test_wrong_reconcile_password_rejected(fake_adapter, credential):
    fake_adapter.verify_result = False
    rotate_credential(credential.pk)
    fake_adapter.verify_result = True
    with pytest.raises(ValueError):
        reconcile_credential(credential.pk, "definitely-wrong-password")


def test_rotation_lock_prevents_concurrent_duplicate(fake_adapter, credential):
    lock = LocalLock(f"credential-rotation:{credential.pk}", ttl=60)
    assert lock.acquire() is True
    try:
        result = rotate_credential(credential.pk)
        assert result["status"] == "skipped"
        assert fake_adapter.change_calls == 0
    finally:
        lock.release()


def test_scheduled_rotation_dispatches_only_eligible(
    fake_adapter, credential, instances, admin_user
):
    # 停用实例和待核对凭证都不应被调度
    instances["data"].rotation_enabled = False
    instances["data"].save(update_fields=["rotation_enabled"])
    result = rotate_all_passwords()
    assert result["dispatched"] == 1
    credential.refresh_from_db()
    assert credential.version == 2
    log = CredentialRotationLog.objects.get(instance=credential.instance)
    assert log.trigger_type == RotationTrigger.SCHEDULED
    assert log.old_version == 1


def test_scheduled_rotation_is_idempotent_within_window(fake_adapter, credential):
    credential.rotated_at = current_rotation_window() + timedelta(minutes=1)
    credential.save(update_fields=["rotated_at"])
    result = rotate_credential(credential.pk, trigger_type=RotationTrigger.SCHEDULED)
    assert result["status"] == "skipped"
    assert "窗口" in result["reason"]
    assert fake_adapter.change_calls == 0

    # 父任务调度也会过滤该凭证
    result = rotate_all_passwords()
    assert result["dispatched"] == 0
    credential.refresh_from_db()
    assert credential.version == 1


def test_overdue_sweep_rotates_past_due_credentials(fake_adapter, credential):
    credential.next_rotation_at = timezone.now() - timedelta(minutes=1)
    credential.save(update_fields=["next_rotation_at"])
    result = rotate_due_passwords()
    assert result["status"] == "success"
    assert result["dispatched"] == 1
    credential.refresh_from_db()
    assert credential.version == 2
    assert credential.status == CredentialStatus.ACTIVE
    assert credential.next_rotation_at > timezone.now()
    # 成功轮换后 next_rotation_at 已推进到下一个 12h 边界，安全网不会重复派发
    assert rotate_due_passwords()["dispatched"] == 0
    assert fake_adapter.change_calls == 1


def test_overdue_sweep_excludes_failed_and_reconciling(fake_adapter, credential):
    credential.status = CredentialStatus.FAILED
    credential.next_rotation_at = timezone.now() - timedelta(hours=1)
    credential.save(update_fields=["status", "next_rotation_at"])
    assert rotate_due_passwords()["dispatched"] == 0
    credential.status = CredentialStatus.RECONCILIATION_REQUIRED
    credential.save(update_fields=["status"])
    assert rotate_due_passwords()["dispatched"] == 0
    credential.refresh_from_db()
    assert credential.version == 1


def test_legacy_key_decryption_and_reencrypt_command(settings, credential):
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()
    old_cipher = Fernet(old_key.encode()).encrypt(b"LegacyPass@123456").decode()
    InstanceCredential.objects.filter(pk=credential.pk).update(
        encrypted_password=old_cipher
    )

    settings.CREDENTIAL_ENCRYPTION_KEY = new_key
    settings.CREDENTIAL_ENCRYPTION_OLD_KEYS = [old_key]
    encryptor = CredentialEncryptor()
    assert encryptor.decrypt(old_cipher) == "LegacyPass@123456"
    with pytest.raises(CredentialDecryptionError):
        CredentialEncryptor(new_key).decrypt(old_cipher)

    output = StringIO()
    call_command("reencrypt_credentials", "--batch-size", "2", stdout=output)
    credential.refresh_from_db()
    assert credential.version == 1
    assert credential.encrypted_password != old_cipher
    assert CredentialEncryptor(new_key).decrypt(credential.encrypted_password) == "LegacyPass@123456"
    assert "updated=1" in output.getvalue()

    again = StringIO()
    call_command("reencrypt_credentials", stdout=again)
    assert "无需迁移" in again.getvalue()


def test_reencrypt_command_dry_run_and_missing_old_key(settings, credential):
    old_key = Fernet.generate_key().decode()
    new_key = Fernet.generate_key().decode()
    old_cipher = Fernet(old_key.encode()).encrypt(b"LegacyPass@123456").decode()
    InstanceCredential.objects.filter(pk=credential.pk).update(
        encrypted_password=old_cipher
    )

    settings.CREDENTIAL_ENCRYPTION_KEY = new_key
    settings.CREDENTIAL_ENCRYPTION_OLD_KEYS = [old_key]
    dry_run = StringIO()
    call_command("reencrypt_credentials", "--dry-run", stdout=dry_run)
    credential.refresh_from_db()
    assert credential.encrypted_password == old_cipher
    assert "dry-run" in dry_run.getvalue()

    # 没有配置旧密钥且主密钥不匹配时，命令在预检查阶段失败且不修改任何行
    settings.CREDENTIAL_ENCRYPTION_OLD_KEYS = []
    with pytest.raises(CommandError):
        call_command("reencrypt_credentials", stdout=StringIO())
    credential.refresh_from_db()
    assert credential.encrypted_password == old_cipher


def test_rotation_api_blocks_reconciliation_required(admin_client, credential, fake_adapter):
    credential.status = CredentialStatus.RECONCILIATION_REQUIRED
    credential.save(update_fields=["status"])
    response = admin_client.post(f"/api/credentials/{credential.pk}/rotate/?sync=1")
    assert response.status_code == 409
    assert "人工核对" in response.data["detail"]
