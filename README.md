# 数据库实例管理系统（DB Sentinel）

一个用于管理企业内部数据库实例的 Django 项目，支持部门、集群、实例的日常维护，以及 TCP 端口探测、数据库账号密码管理、定时改密、每日资产统计、接口耗时记录和每小时系统评测。

![登录页](docs/screenshots/login.png)

![控制台首页](docs/screenshots/dashboard.png)

## 功能

| 模块 | 说明 |
| --- | --- |
| 部门 / 集群 / 实例 | 完整的增删改查接口，支持筛选、搜索、分页和权限控制 |
| TCP 端口探测 | `POST /api/instances/{id}/connectivity-check/`，同步返回结果，也支持 `?async=1` 异步执行 |
| 凭证管理 | 每个实例维护一套数据库账号凭证，密码使用 Fernet 加密保存，接口不返回密码 |
| 密码轮换 | Celery Beat 每天 00:00、12:00 触发，使用 MySQL/PostgreSQL 适配器真实修改目标库密码，并记录轮换历史 |
| 资产统计 | 每天 00:00 按部门和集群统计实例数量，支持手动按日期重算 |
| 请求耗时中间件 | 记录接口方法、路径、状态码、耗时和 request_id，并返回 `X-Request-Duration-Ms` |
| 系统评测与告警 | 每小时执行平台健康、迁移、统计、凭证和受管实例连接/登录检查，异常时汇总错误原因并发送邮件 |
| 其他 | 角色权限、操作审计、探测/轮换历史、Token 过期、日志清理、离线接口文档 |

## 技术栈

- Python 3.11
- Django 5.2 + Django REST Framework
- Celery 5 + Redis
- PostgreSQL 16
- cryptography（Fernet）
- PyMySQL / psycopg
- Docker Compose
- 原生 JavaScript 控制台，无前端构建流程

## 快速启动

仓库不包含 `.env`。首次运行前先复制 `.env.example` 为 `.env`，并修改其中的密钥、数据库密码、邮箱配置以及初始管理员账号：

```powershell
Copy-Item .env.example .env
```

初始管理员通过 `.env` 中的 `SEED_ADMIN_USERNAME`、`SEED_ADMIN_PASSWORD` 创建；这些配置只在新建数据卷后的首次初始化时写入，仓库源码不保存真实账号。SMTP 授权码、数据库密码和 Fernet 密钥同理，全部由本地 `.env` 提供。

```powershell
docker compose up -d --build
docker compose ps
```

首次启动时，Web 容器会依次执行静态文件收集、数据库迁移、初始化初始管理员和示例数据，然后启动 Gunicorn。Worker 和 Beat 会在 Web 健康后启动。

访问地址：

- 控制台：<http://127.0.0.1:8110/>
- 接口文档：<http://127.0.0.1:8110/api/docs/>
- 健康检查：<http://127.0.0.1:8110/health/>
- Django 后台：<http://127.0.0.1:8110/admin/>

### 登录账号

登录账号由本地 `.env` 决定：

```dotenv
SEED_ADMIN_USERNAME=admin
SEED_ADMIN_PASSWORD=change-this-password
```

使用 `docker compose exec web python manage.py seed_demo` 初始化时，脚本会自动创建这个超级管理员。仓库模板里的值只是示例，请替换成自己的账号和较强的密码。系统支持超级管理员、部门管理员和运维人员三种角色；其他账号可以在 Django 后台创建。

重新初始化演示数据会同时删除 PostgreSQL、Redis 和目标 MySQL 的数据卷：

```powershell
docker compose down -v
docker compose up -d --build
```

### 本地开发

只启动依赖服务，然后使用 `uv` 和 `runserver`：

```powershell
docker compose up -d postgres redis mysql-target
uv sync
uv run python manage.py migrate
uv run python manage.py seed_demo
uv run python manage.py runserver 127.0.0.1:8111
```

如需本地的 Celery Worker / Beat：

```powershell
uv run celery -A config worker -l info -P solo
uv run celery -A config beat -l info
```

Docker 中已经运行 Worker / Beat 时，不需要再在本地重复启动。

## 端口

| 服务 | 端口 |
| --- | --- |
| Web | 8110 |
| PostgreSQL | 5435 |
| Redis | 6382 |
| MySQL 目标库 | 3309 |

数据库端口只绑定 `127.0.0.1`，Web 端口为 `8110`，均避开了本机已占用的常用开发端口。

## 数据模型

```text
Department 1 ── N Cluster 1 ── N DatabaseInstance
                                │
                                ├── 1:1 InstanceCredential
                                ├── 1:N ConnectivityCheck
                                └── 1:N CredentialRotationLog

Department 1 ── N Cluster 1 ── N DailyInstanceStatistic
```

| 模型 | 主要字段 |
| --- | --- |
| Department | name、code、description |
| Cluster | name、code、department、db_type |
| DatabaseInstance | name、host、port、db_type、cluster、environment、status、is_active、is_deleted |
| InstanceCredential | instance、username、account_host、encrypted_password、version、status、next_rotation_at |
| CredentialRotationLog | instance、触发人、旧/新版本、触发方式、状态、错误信息 |
| ConnectivityCheck | instance、状态、握手耗时、解析 IP、错误信息、触发方式 |
| DailyInstanceStatistic | department、cluster、statistic_date、instance_count、active_instance_count |
| RequestLog | method、path、status_code、duration_ms、request_id |
| AuditLog | 操作人、动作、对象、摘要、部门、IP |

实例只通过 Cluster 关联部门；删除实例采用软删除，以保留历史探测、轮换和统计关联。部门有集群、集群有实例或统计快照时，删除会被外键保护拒绝。

## 接口

登录后使用 Token 认证：

```http
Authorization: Token <token>
```

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/login/` | 登录 |
| POST | `/api/auth/logout/` | 注销 |
| GET | `/api/auth/me/` | 当前用户 |
| GET/POST | `/api/departments/` | 部门列表、创建 |
| GET/PUT/PATCH/DELETE | `/api/departments/{id}/` | 部门详情、更新、删除 |
| GET/POST | `/api/clusters/` | 集群列表、创建 |
| GET/PUT/PATCH/DELETE | `/api/clusters/{id}/` | 集群详情、更新、删除 |
| GET/POST | `/api/instances/` | 实例列表、创建，支持按部门、集群、类型、环境筛选 |
| GET/PUT/PATCH/DELETE | `/api/instances/{id}/` | 实例详情、更新、软删除 |
| POST | `/api/instances/{id}/connectivity-check/` | TCP 探测，默认同步，`?async=1` 异步 |
| POST | `/api/instances/{id}/restore/` | 恢复软删除实例 |
| GET/POST | `/api/credentials/` | 凭证列表、登记 |
| GET/DELETE | `/api/credentials/{id}/` | 查看、删除平台凭证 |
| POST | `/api/credentials/{id}/rotate/` | 手动轮换，默认异步，`?sync=1` 同步 |
| POST | `/api/credentials/{id}/reconcile/` | 人工核对待处理的凭证 |
| GET | `/api/connectivity-checks/` | 探测历史 |
| GET | `/api/rotation-logs/` | 轮换历史 |
| GET | `/api/statistics/` | 每日统计 |
| POST | `/api/statistics/calculate/` | 按日期重算统计 |
| GET | `/api/request-logs/` | 请求耗时记录 |
| GET | `/api/audit-logs/` | 操作审计 |
| GET | `/api/dashboard/overview/` | 首页汇总数据 |
| GET | `/api/schema/`、`/api/docs/`、`/api/redoc/` | 接口文档 |

PowerShell 登录示例：

```powershell
$base = "http://127.0.0.1:8110"
$username = "admin"
$password = "change-this-password"
$body = @{ username = $username; password = $password } | ConvertTo-Json
$login = Invoke-RestMethod -Method Post -Uri "$base/api/auth/login/" `
  -ContentType "application/json" -Body $body
$headers = @{ Authorization = "Token $($login.token)" }

Invoke-RestMethod -Uri "$base/api/instances/" -Headers $headers

$instance = (Invoke-RestMethod -Uri "$base/api/instances/?search=user-db-01" -Headers $headers).results[0]
Invoke-RestMethod -Method Post -Uri "$base/api/instances/$($instance.id)/connectivity-check/" -Headers $headers
```

## 定时任务

| 任务 | 时间 | 说明 |
| --- | --- | --- |
| 密码轮换 | 每天 00:00、12:00 | 轮换启用实例的已登记凭证 |
| 到期补偿 | 每 10 分钟 | 补发错过窗口的到期凭证 |
| 每日统计 | 每天 00:00 | 写入部门 × 集群统计快照 |
| TCP 探测 | 每小时整点 | 探测启用中的实例 |
| 请求日志清理 | 每天 03:30 | 删除超过 30 天的请求耗时日志 |
| 系统评测 | 每小时第 15 分钟 | 巡检平台、统计、凭证和受管实例，异常时发送邮件 |

密码轮换的主要流程：

1. 读取待轮换凭证并使用分布式锁；
2. 生成 32 位随机密码；
3. 使用高权限管理账号真实修改目标数据库密码；
4. 用新密码重新连接验证；
5. 验证通过后加密写回平台凭证并记录日志。

如果目标库已改密但平台写回失败，凭证会进入 `reconciliation_required`，需要管理员通过接口验证目标库当前密码后再恢复，避免盲目重试覆盖密码。

## 系统评测与邮件告警

每小时第 15 分钟会执行一轮系统评测，检查以下内容：

- 平台 PostgreSQL 连接；
- Redis 连接；
- 是否存在未执行的数据库迁移；
- 今天是否已生成每日统计快照；
- 每个启用且已登记凭证的实例：TCP 端口是否可达，以及使用平台保存的凭证能否真实登录目标数据库；
- 每条启用实例凭证的状态，包括轮换失败、待人工核对、轮换状态卡住和轮换逾期。

只要存在异常检查项，就会把失败检查项和脱敏后的错误原因汇总发送到收件邮箱。没有异常时不发送邮件。评测结果和邮件发送状态会保存到数据库，可在控制台“系统评测”页面查看，也可以通过接口访问：

- 查看评测历史：`GET /api/evaluations/`
- 手动执行一次评测：`POST /api/evaluations/run/`

![系统评测](docs/screenshots/evaluations.png)

### 邮箱配置

仓库不包含真实邮箱地址。以 QQ 邮箱为例，在本地 `.env` 中填写：

```dotenv
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.qq.com
EMAIL_PORT=465
EMAIL_USE_SSL=true
EMAIL_USE_TLS=false
EMAIL_HOST_USER=your-email@example.com
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=your-email@example.com
EVALUATION_ALERT_RECIPIENTS=alerts@example.com
```

将 `EMAIL_HOST_USER` 和 `DEFAULT_FROM_EMAIL` 改成发件邮箱，`EVALUATION_ALERT_RECIPIENTS` 改成收件邮箱。`EMAIL_HOST_PASSWORD` 必须填写 QQ 邮箱的 **SMTP 授权码**（在 QQ 邮箱“设置 → 账户 → POP3/IMAP/SMTP 服务”中开启并生成），不是邮箱登录密码。修改 `.env` 后需要重启 web 和 worker 容器。未填写授权码时评测仍会执行并保留记录，但邮件状态会显示为“未配置邮箱”，不会真正发信。

配置完成后可先发送一封测试邮件验证：

```powershell
docker compose exec web python manage.py send_test_email
```

测试邮件发送成功后，`POST /api/evaluations/run/` 触发的失败告警或下一次整点评测就会使用同一套 SMTP 配置。

## 测试

```powershell
uv run pytest -q
uv run ruff check .
uv run python manage.py check
```

当前共有 66 个测试，覆盖 CRUD、权限、TCP 探测、凭证加密、密码轮换、人工核对、统计算法、中间件、日志清理、Token 过期、系统评测和邮件告警等流程。

可重复执行的接口冒烟测试：

```powershell
uv run python scripts/smoke_test.py
```

## 目录

```text
Django_03/
├── manage.py
├── config/
│   ├── settings/
│   ├── celery.py
│   ├── urls.py
│   └── views.py
├── apps/
│   ├── accounts/         登录、用户、角色权限、初始化数据
│   ├── departments/      部门
│   ├── clusters/         集群
│   ├── instances/        实例与 TCP 探测入口
│   ├── credentials/      凭证、加密、MySQL/PostgreSQL 适配器、轮换
│   ├── connectivity/     连通性探测记录
│   ├── statistics/       每日统计
│   ├── evaluations/      每小时系统评测与邮件告警
│   └── observability/    请求耗时、审计、仪表盘数据
├── common/               通用权限、分页、锁、校验和审计
├── templates/index.html  控制台页面
├── static/web/           控制台样式与脚本
├── docker-compose.yml
├── Dockerfile
├── entrypoint.sh
├── scripts/smoke_test.py
├── docs/screenshots/
└── tests/
```

## 说明

- TCP 探测只判断 IP 和端口的 TCP 握手是否成功，不等同于数据库账号能登录成功。
- 请求中间件统计的是 Django 处理耗时，不包含客户端网络传输时间。
- 凭证中只保存加密后的密码；接口不会返回明文或密文。
- 密码轮换的调度时间为每天 00:00 和 12:00，如果服务在窗口期间停机，每 10 分钟一次的到期补偿任务会处理未完成的凭证。
- 管理员账号、密码、邮箱地址、SMTP 授权码、数据库密码和加密密钥都由本地 `.env` 提供，不要提交到版本库。
