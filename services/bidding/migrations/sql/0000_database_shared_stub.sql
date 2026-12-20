-- Database-level bootstrap (run once per database, not per tenant).
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS bidboard_shared;

CREATE OR REPLACE FUNCTION bidboard_shared.current_tenant() RETURNS uuid
  LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
  $$;

CREATE OR REPLACE FUNCTION bidboard_shared.current_guest() RETURNS uuid
  LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.guest_token_id', true), '')::uuid
  $$;