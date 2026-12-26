"""pytest 公共 fixture。"""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.clusters.models import Cluster, DatabaseType
from apps.departments.models import Department
from apps.instances.models import DatabaseInstance, Environment


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_superuser(
        username="admin_test",
        email="admin_test@example.com",
        password="AdminPass@123456",
        role=UserRole.ADMIN,
    )


@pytest.fixture
def departments(db):
    rd = Department.objects.create(name="研发部", code="rd-test")
    data = Department.objects.create(name="数据部", code="data-test")
    return {"rd": rd, "data": data}


@pytest.fixture
def dept_admin(db, departments):
    return User.objects.create_user(
        username="dept_admin_test",
        password="DeptAdmin@123456",
        role=UserRole.DEPARTMENT_ADMIN,
        department=departments["rd"],
    )


@pytest.fixture
def operator(db, departments):
    return User.objects.create_user(
        username="operator_test",
        password="Operator@123456",
        role=UserRole.OPERATOR,
        department=departments["rd"],
    )


@pytest.fixture
def clusters(db, departments):
    rd_mysql = Cluster.objects.create(
        name="用户集群",
        code="user-cluster-test",
        department=departments["rd"],
        db_type=DatabaseType.MYSQL,
    )
    data_pg = Cluster.objects.create(
        name="分析集群",
        code="analysis-cluster-test",
        department=departments["data"],
        db_type=DatabaseType.POSTGRESQL,
    )
    return {"rd_mysql": rd_mysql, "data_pg": data_pg}


@pytest.fixture
def instances(db, clusters):
    rd_instance = DatabaseInstance.objects.create(
        name="user-db-test",
        host="127.0.0.1",
        port=33065,
        db_type=DatabaseType.MYSQL,
        cluster=clusters["rd_mysql"],
        environment=Environment.PROD,
    )
    data_instance = DatabaseInstance.objects.create(
        name="analysis-db-test",
        host="127.0.0.1",
        port=54325,
        db_type=DatabaseType.POSTGRESQL,
        cluster=clusters["data_pg"],
        environment=Environment.PROD,
    )
    return {"rd": rd_instance, "data": data_instance}


@pytest.fixture
def admin_client(admin_user):
    client = APIClient()
    client.force_authenticate(user=admin_user)
    return client


@pytest.fixture
def dept_admin_client(dept_admin):
    client = APIClient()
    client.force_authenticate(user=dept_admin)
    return client


@pytest.fixture
def operator_client(operator):
    client = APIClient()
    client.force_authenticate(user=operator)
    return client
