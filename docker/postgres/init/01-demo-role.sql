-- 初始化可被真实轮换的 PostgreSQL 演示角色。
-- 平台业务账号 sentinel 是 POSTGRES_USER，拥有超级权限，可在 ALTER ROLE 时修改该角色密码。
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'demo_pg') THEN
        CREATE ROLE demo_pg LOGIN PASSWORD 'DemoPg@123456';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE db_sentinel TO demo_pg;
