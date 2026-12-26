"""自动化测试配置：SQLite 内存库 + 本地锁 + Celery eager 模式。"""

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = "test-secret-key-only-not-for-production-0123456789"
ALLOWED_HOSTS = ["*"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# 测试固定使用的 Fernet key，仅用于自动化测试
CREDENTIAL_ENCRYPTION_KEY = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="
ROTATION_LOCK_BACKEND = "common.locks.LocalLock"
ROTATION_ADMIN_CREDENTIALS = {
    "mysql": {"username": "root", "password": "test-mysql-admin-password"},
    "postgresql": {"username": "postgres", "password": "test-pg-admin-password"},
}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_BROKER_URL = "memory://"
CELERY_RESULT_BACKEND = "cache+memory://"
CELERY_TASK_ACKS_LATE = False

PROBE_TIMEOUT_SECONDS = 0.5
PROBE_RESTRICT_NETWORKS = True
PROBE_ALLOWED_NETWORKS = ["127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]

REQUEST_LOG_ENABLED = True

# 测试环境使用内存邮件后端，避免依赖真实 SMTP
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
EMAIL_HOST_USER = "test@example.com"
EMAIL_HOST_PASSWORD = "test-email-password"
DEFAULT_FROM_EMAIL = "test@example.com"
EVALUATION_ALERT_RECIPIENTS = ["alerts@example.com"]
EVALUATION_STALE_ROTATION_MINUTES = 10
EVALUATION_OVERDUE_GRACE_MINUTES = 60
EVALUATION_LOCK_TTL_SECONDS = 900
