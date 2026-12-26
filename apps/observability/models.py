"""可观测性模型：请求耗时日志与操作审计。"""

from django.db import models


class RequestLog(models.Model):
    method = models.CharField("HTTP 方法", max_length=10)
    path = models.CharField("请求路径", max_length=500)
    status_code = models.PositiveSmallIntegerField("HTTP 状态码")
    duration_ms = models.FloatField("请求处理耗时（毫秒）")
    request_id = models.CharField("请求 ID", max_length=64, blank=True, default="", db_index=True)
    client_ip = models.CharField("客户端 IP", max_length=64, blank=True, default="")
    created_at = models.DateTimeField("请求时间", auto_now_add=True, db_index=True)

    class Meta:
        db_table = "request_log"
        verbose_name = "请求耗时日志"
        verbose_name_plural = "请求耗时日志"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["status_code", "created_at"], name="idx_request_status_time"),
        ]

    def __str__(self) -> str:
        return f"{self.method} {self.path} {self.status_code} {self.duration_ms:.2f}ms"


class AuditLog(models.Model):
    """业务操作审计。metadata 中禁止写入密码、Token 等敏感字段。"""

    actor = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="操作人",
    )
    actor_username = models.CharField("操作人用户名", max_length=150, blank=True, default="")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="所属部门",
    )
    action = models.CharField("动作", max_length=64)
    object_type = models.CharField("对象类型", max_length=64)
    object_id = models.CharField("对象 ID", max_length=64, blank=True, default="")
    summary = models.CharField("摘要", max_length=255, blank=True, default="")
    metadata = models.JSONField("附加信息", default=dict, blank=True)
    ip_address = models.CharField("来源 IP", max_length=64, blank=True, default="")
    created_at = models.DateTimeField("操作时间", auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_log"
        verbose_name = "操作审计"
        verbose_name_plural = "操作审计"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["department", "created_at"], name="idx_audit_dept_time"),
            models.Index(fields=["action"], name="idx_audit_action"),
        ]

    def __str__(self) -> str:
        return f"{self.actor_username} {self.action} {self.object_type}:{self.object_id}"
