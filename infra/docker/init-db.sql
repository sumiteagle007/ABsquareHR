-- ABsquareHR Local PostgreSQL Initialization Script
-- Runs automatically on fresh Postgres container startup.

CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Dedicated schema for RLS helper functions
CREATE SCHEMA IF NOT EXISTS app;

-- Non-superuser, non-owner runtime role (cannot bypass FORCE ROW LEVEL SECURITY)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'karyahr_app') THEN
    CREATE ROLE karyahr_app WITH LOGIN PASSWORD 'karyahr_app_dev_secret' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
  END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO karyahr_app;
GRANT USAGE ON SCHEMA app TO karyahr_app;

-- Default privileges for objects created by karyahr_migrator
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO karyahr_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO karyahr_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT EXECUTE ON FUNCTIONS TO karyahr_app;
