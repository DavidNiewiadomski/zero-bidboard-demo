CREATE TABLE firm (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  name text NOT NULL,
  name_normalized text NOT NULL,                            -- lower, punctuation and legal suffixes stripped
  firm_roles text[] NOT NULL DEFAULT '{}',                  -- firm_role enum values
  trades_csi text[] NOT NULL DEFAULT '{}',                  -- CSI division or section codes: '26', '26 24 16'
  website text, email_domain text,
  address_line1 text, city text, region text, postal_code text, country char(2) NOT NULL DEFAULT 'US',
  geo_lat numeric(9,6), geo_lng numeric(9,6),
  global_firm_id uuid,                                      -- optional link to a shared directory (Phase 3)
  origin_company_id text,                                   -- Origin cw_company_id or Attio record id, read-only
  is_self boolean NOT NULL DEFAULT false,                   -- exactly one per tenant: the org's own firm
  do_not_invite boolean NOT NULL DEFAULT false,
  do_not_bid boolean NOT NULL DEFAULT false,                -- excluded issuer (sub gate)
  notes text
);
CREATE UNIQUE INDEX firm_dedupe ON firm (tenant_id, name_normalized, COALESCE(city,''), COALESCE(region,''))
  WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX firm_one_self ON firm (tenant_id) WHERE is_self;
CREATE INDEX firm_trgm ON firm USING gin (name_normalized gin_trgm_ops);

-- 3. contact: person at a firm (PII)
CREATE TABLE contact (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  firm_id uuid NOT NULL REFERENCES firm(id),
  first_name text, last_name text, title text,
  email text, phone text,
  role_tags text[] NOT NULL DEFAULT '{}',                   -- estimator, pm, procurement, owner_contact, signer ...
  origin_contact_ref text,
  do_not_contact boolean NOT NULL DEFAULT false,
  pseudonymized_at timestamptz                              -- set by right-to-delete; name and email nulled
);
CREATE INDEX contact_firm ON contact (tenant_id, firm_id) WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX contact_email ON contact (tenant_id, lower(email)) WHERE email IS NOT NULL AND deleted_at IS NULL;


CREATE TABLE bidder_profile (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  firm_id uuid NOT NULL REFERENCES firm(id),
  trades_csi text[] NOT NULL DEFAULT '{}',
  naics text[] NOT NULL DEFAULT '{}',
  geographies jsonb NOT NULL DEFAULT '[]',
  notes text,
  UNIQUE (tenant_id, firm_id)
);
