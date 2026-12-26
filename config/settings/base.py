"""DB Sentinel 基础配置。

所有运行环境共享本文件；development / production / test 只覆盖差异项。
敏感配置全部从环境变量或 .env 注入，绝不硬编码到业务代码或提交到版本库。
"""

from __future__ import annotations

import os
from pathlib import Path

from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env")


def env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_int(key: str, default: int) -> int:
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def env_float(key: str, default: float) -> float:
    try:
        return float(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def env_list(key: str, default: str = "") -> list[str]:
    raw = os.environ.get(key, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = env("SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY 未配置，请复制 .env.example 为 .env 并填写随机密钥")

DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "127.0.0.1,localhost,testserver")
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS",
    "http://127.0.0.1:8110,http://localhost:8110",
)

# 自定义用户模型必须在第一次迁移前确定
AUTH_USER_MODEL = "accounts.User"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # 第三方
    "rest_framework",
    "rest_framework.authtoken",
    "django_filters",
    "drf_spectacular_sidecar",
    "drf_spectacular",
    # 业务 App
    "apps.accounts.apps.AccountsConfig",
    "apps.departments.apps.DepartmentsConfig",
    "apps.clusters.apps.ClustersConfig",
    "apps.instances.apps.InstancesConfig",
    "apps.credentials.apps.CredentialsConfig",
    "apps.connectivity.apps.ConnectivityConfig",
    "apps.statistics.apps.StatisticsConfig",
    "apps.evaluations.apps.EvaluationsConfig",
    "apps.observability.apps.ObservabilityConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # 自定义中间件放在末位：离 View 最近，能拿到最终状态码与完整处理耗时
    "apps.observability.middleware.RequestTimingMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# 平台自身业务库：PostgreSQL
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "db_sentinel"),
        "USER": env("POSTGRES_USER", "sentinel"),
        "PASSWORD": env("POSTGRES_PASSWORD", "local_dev_password"),
        "HOST": env("POSTGRES_HOST", "127.0.0.1"),
        "PORT": env("POSTGRES_PORT", "5435"),
        "CONN_MAX_AGE": env_int("POSTGRES_CONN_MAX_AGE", 60),
        "CONN_HEALTH_CHECKS": True,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# DRF
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.ExpiringTokenAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "common.exceptions.api_exception_handler",
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    "DEFAULT_PARSER_CLASSES": [
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.FormParser",
        "rest_framework.parsers.MultiPartParser",
    ],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "DB Sentinel API",
    "DESCRIPTION": "企业数据库实例资产管理与运维平台 RESTful API 文档",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SORT_OPERATIONS": False,
    # 离线内网环境也能加载 Swagger UI / ReDoc（由 drf-spectacular-sidecar 提供静态资源）
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "REDOC_DIST": "SIDECAR",
    "ENUM_NAME_OVERRIDES": {
        # 三个任务触发方式选择集内容相同，统一使用一个枚举名，避免 OpenAPI 组件名冲突
        "TriggerTypeEnum": "apps.credentials.models.RotationTrigger.choices",
    },
}

# ---------------------------------------------------------------------------
# Celery：Redis 同时承担 Broker 与 Result Backend
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL", "redis://127.0.0.1:6382/0")
CELERY_BROKER_URL = env("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6382/1")
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_SOFT_TIME_LIMIT = env_int("CELERY_TASK_SOFT_TIME_LIMIT", 50)
CELERY_TASK_TIME_LIMIT = env_int("CELERY_TASK_TIME_LIMIT", 60)
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TIMEZONE = TIME_ZONE
CELERY_ENABLE_UTC = True
CELERY_RESULT_EXPIRES = 3600

CELERY_BEAT_SCHEDULE = {
    # 每 12 小时固定轮换：每天 00:00 与 12:00
    "rotate-passwords-every-12h": {
        "task": "apps.credentials.tasks.rotate_all_passwords",
        "schedule": crontab(hour="0,12", minute=0),
    },
    # 安全网：每 10 分钟补发错过 00:00/12:00 窗口的到期轮换（不含 FAILED，避免热重试）
    "rotate-overdue-passwords": {
        "task": "apps.credentials.tasks.rotate_due_passwords",
        "schedule": crontab(minute="*/10"),
    },
    # 每天 00:00 按部门和集群维度统计实例数量
    "daily-instance-statistics": {
        "task": "apps.statistics.tasks.calculate_statistics",
        "schedule": crontab(hour=0, minute=0),
    },
    # 每小时整点探测所有启用实例的 TCP 连通性
    "scheduled-connectivity-checks": {
        "task": "apps.connectivity.tasks.scheduled_connectivity_checks",
        "schedule": crontab(minute=0),
    },
    # 每天 03:30 清理超过保留期的请求耗时日志
    "cleanup-request-logs": {
        "task": "apps.observability.tasks.cleanup_request_logs",
        "schedule": crontab(hour=3, minute=30),
    },
    # 每小时第 15 分钟执行系统评测；存在异常时发送邮件告警
    "hourly-system-evaluation": {
        "task": "apps.evaluations.tasks.run_hourly_evaluation",
        "schedule": crontab(minute=15),
    },
}

# ---------------------------------------------------------------------------
# 凭证加密、轮换和高权限管理账号
# ---------------------------------------------------------------------------
CREDENTIAL_ENCRYPTION_KEY = env("CREDENTIAL_ENCRYPTION_KEY")
# 可选的旧密钥列表（逗号分隔），仅在密钥轮换过渡期用于解密旧密文；
# 新密文始终使用 CREDENTIAL_ENCRYPTION_KEY 加密。
CREDENTIAL_ENCRYPTION_OLD_KEYS = env_list("CREDENTIAL_ENCRYPTION_OLD_KEYS", "")
CREDENTIAL_KEY_VERSION = env("CREDENTIAL_KEY_VERSION", "v1")
ROTATION_INTERVAL_HOURS = env_int("ROTATION_INTERVAL_HOURS", 12)
ROTATION_LOCK_TTL_SECONDS = env_int("ROTATION_LOCK_TTL_SECONDS", 120)
ROTATION_LOCK_BACKEND = env("ROTATION_LOCK_BACKEND", "common.locks.RedisLock")

# 管理账号单独通过环境变量注入，与平台中登记的“被轮换账号”分离
ROTATION_ADMIN_CREDENTIALS = {
    "mysql": {
        "username": env("ROTATION_ADMIN_MYSQL_USERNAME", "root"),
        "password": env("ROTATION_ADMIN_MYSQL_PASSWORD", ""),
    },
    "postgresql": {
        "username": env("ROTATION_ADMIN_POSTGRESQL_USERNAME", "sentinel"),
        "password": env("ROTATION_ADMIN_POSTGRESQL_PASSWORD", ""),
    },
}
ROTATION_ADMIN_POSTGRESQL_DBNAME = env("ROTATION_ADMIN_POSTGRESQL_DBNAME", "postgres")

# ---------------------------------------------------------------------------
# TCP 连通性探测
# ---------------------------------------------------------------------------
PROBE_TIMEOUT_SECONDS = env_float("PROBE_TIMEOUT_SECONDS", 2.0)
PROBE_RESTRICT_NETWORKS = env_bool("PROBE_RESTRICT_NETWORKS", True)
PROBE_ALLOWED_NETWORKS = env_list(
    "PROBE_ALLOWED_NETWORKS",
    "127.0.0.0/8,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16",
)

# ---------------------------------------------------------------------------
# 请求耗时监控
# ---------------------------------------------------------------------------
REQUEST_LOG_ENABLED = env_bool("REQUEST_LOG_ENABLED", True)
# 请求日志保留天数；<=0 表示关闭自动清理。每天 03:30 由 Beat 清理一次。
REQUEST_LOG_RETENTION_DAYS = env_int("REQUEST_LOG_RETENTION_DAYS", 30)
REQUEST_LOG_CLEANUP_BATCH_SIZE = env_int("REQUEST_LOG_CLEANUP_BATCH_SIZE", 5000)
REQUEST_LOG_CLEANUP_LOCK_TTL_SECONDS = env_int("REQUEST_LOG_CLEANUP_LOCK_TTL_SECONDS", 300)
REQUEST_LOG_SKIP_PREFIXES = (
    "/static/",
    "/favicon.ico",
    "/health/",
    "/api/schema",
    "/api/docs",
    "/api/redoc",
)

# DRF Token 有效期（小时）；<=0 表示永不过期。过期 Token 返回 401，重新登录后签发新 Token。
AUTH_TOKEN_TTL_HOURS = env_int("AUTH_TOKEN_TTL_HOURS", 24)

# ---------------------------------------------------------------------------
# 邮箱与系统评测告警
# ---------------------------------------------------------------------------
# QQ 邮箱 SMTP：EMAIL_HOST_PASSWORD 必须是 QQ 邮箱“SMTP 授权码”，不是登录密码
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "smtp.qq.com")
EMAIL_PORT = env_int("EMAIL_PORT", 465)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", True)
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 10)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER)
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# 每小时评测发现异常时发送给这些收件人（逗号分隔，在 .env 中配置）
EVALUATION_ALERT_RECIPIENTS = env_list("EVALUATION_ALERT_RECIPIENTS", "")
EVALUATION_STALE_ROTATION_MINUTES = env_int("EVALUATION_STALE_ROTATION_MINUTES", 10)
EVALUATION_OVERDUE_GRACE_MINUTES = env_int("EVALUATION_OVERDUE_GRACE_MINUTES", 60)
EVALUATION_LOCK_TTL_SECONDS = env_int("EVALUATION_LOCK_TTL_SECONDS", 900)

# ---------------------------------------------------------------------------
# 日志
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "[{asctime}] {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "db_sentinel": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
