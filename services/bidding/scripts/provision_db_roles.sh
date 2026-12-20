#!/usr/bin/env bash
# One-time Postgres role setup for bidboard_shared RLS tests (requires superuser).
set -euo pipefail
DB="${1:-bidding}"
sudo -u postgres psql -d "$DB" -v ON_ERROR_STOP=1 <<'SQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_sharing_fn') THEN
    CREATE ROLE bidding_sharing_fn NOLOGIN BYPASSRLS;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_app') THEN
    CREATE ROLE bidding_app NOLOGIN;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_worker') THEN
    CREATE ROLE bidding_worker NOLOGIN;
  END IF;
  GRANT bidding_app TO bidding;
  GRANT bidding_worker TO bidding;
  GRANT bidding_sharing_fn TO bidding;
END $$;
SQL
echo "provision_db_roles: ok"