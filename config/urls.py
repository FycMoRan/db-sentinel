"""项目 URL 总入口。"""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from apps.accounts.views import LoginView, LogoutView, MeView
from apps.clusters.views import ClusterViewSet
from apps.connectivity.views import ConnectivityCheckViewSet
from apps.credentials.views import CredentialRotationLogViewSet, InstanceCredentialViewSet
from apps.departments.views import DepartmentViewSet
from apps.evaluations.views import EvaluationRunViewSet
from apps.instances.views import DatabaseInstanceViewSet
from apps.observability.views import (
    AuditLogViewSet,
    DashboardOverviewView,
    RequestLogViewSet,
)
from apps.statistics.views import DailyInstanceStatisticViewSet
from config.views import health, index

router = DefaultRouter()
router.register("departments", DepartmentViewSet, basename="department")
router.register("clusters", ClusterViewSet, basename="cluster")
router.register("instances", DatabaseInstanceViewSet, basename="instance")
router.register("credentials", InstanceCredentialViewSet, basename="credential")
router.register("connectivity-checks", ConnectivityCheckViewSet, basename="connectivity-check")
router.register("rotation-logs", CredentialRotationLogViewSet, basename="rotation-log")
router.register("statistics", DailyInstanceStatisticViewSet, basename="statistic")
router.register("request-logs", RequestLogViewSet, basename="request-log")
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
router.register("evaluations", EvaluationRunViewSet, basename="evaluation")

admin.site.site_header = "DB Sentinel 管理后台"
admin.site.site_title = "DB Sentinel"
admin.site.index_title = "企业数据库实例资产管理"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("favicon.ico", RedirectView.as_view(url="/static/web/favicon.svg", permanent=True)),
    path("", index, name="index"),
    path("api/auth/login/", LoginView.as_view(), name="auth-login"),
    path("api/auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("api/auth/me/", MeView.as_view(), name="auth-me"),
    path("api/dashboard/overview/", DashboardOverviewView.as_view(), name="dashboard-overview"),
    path("api-auth/", include("rest_framework.urls")),
    path("api/", include(router.urls)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
