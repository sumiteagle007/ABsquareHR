-- ABsquareHR Local PostgreSQL Initialization Script
-- Runs automatically on fresh Postgres container startup.

CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Dedicated schema for RLS helper functions
CREATE SCHEMA IF NOT EXISTS app;

-- Non-superuser, non-owner runtime role (cannot bypass FORCE ROW LEVEL SECURITY)
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'absquarehr_app') THEN
    CREATE ROLE absquarehr_app WITH LOGIN PASSWORD 'absquarehr_app_dev_secret' NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
  END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO absquarehr_app;
GRANT USAGE ON SCHEMA app TO absquarehr_app;

-- Default privileges for objects created by absquarehr_migrator
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO absquarehr_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO absquarehr_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA app GRANT EXECUTE ON FUNCTIONS TO absquarehr_app;
