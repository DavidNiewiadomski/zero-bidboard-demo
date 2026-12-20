-- BB-012: bidboard_shared cross-tenant publish layer (spec §4.3). Database-level; run via bootstrap_database.py.

CREATE SCHEMA IF NOT EXISTS bidboard_shared;

CREATE OR REPLACE FUNCTION bidboard_shared.current_tenant() RETURNS uuid
  LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
  $$;

CREATE OR REPLACE FUNCTION bidboard_shared.current_guest() RETURNS uuid
  LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.guest_token_id', true), '')::uuid
  $$;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_owner') THEN
    BEGIN
      CREATE ROLE bidding_owner NOLOGIN;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_sharing_fn') THEN
    BEGIN
      CREATE ROLE bidding_sharing_fn NOLOGIN BYPASSRLS;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_app') THEN
    BEGIN
      CREATE ROLE bidding_app NOLOGIN;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_worker') THEN
    BEGIN
      CREATE ROLE bidding_worker NOLOGIN;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
END $$;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_app') THEN
    BEGIN
      GRANT bidding_app TO bidding;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_worker') THEN
    BEGIN
      GRANT bidding_worker TO bidding;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_sharing_fn') THEN
    BEGIN
      GRANT bidding_sharing_fn TO bidding;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
END $$;

CREATE TABLE IF NOT EXISTS bidboard_shared.shared_solicitation (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  issuer_tenant_id uuid NOT NULL,
  issuer_solicitation_id uuid NOT NULL,
  issuer_display_name text NOT NULL,
  solicitation_number text,
  title text NOT NULL,
  solicitation_type text NOT NULL,
  delivery_method text,
  visibility text NOT NULL CHECK (visibility IN ('invite_only','network','public')),
  status text NOT NULL DEFAULT 'issued'
    CHECK (status IN ('issued','closed_for_responses','opened','awarded','cancelled','archived')),
  location_text text,
  state text,
  csi_divisions text[] NOT NULL DEFAULT '{}',
  teaser jsonb NOT NULL DEFAULT '{}',
  detail jsonb NOT NULL DEFAULT '{}',
  nda_required boolean NOT NULL DEFAULT false,
  sealed boolean NOT NULL DEFAULT false,
  plan_holder_visibility text NOT NULL DEFAULT 'issuer_only'
    CHECK (plan_holder_visibility IN ('hidden','issuer_only','bidders','public')),
  qa_anonymity boolean NOT NULL DEFAULT true,
  prebid_at timestamptz,
  prebid_mandatory boolean NOT NULL DEFAULT false,
  qa_deadline_at timestamptz,
  due_at timestamptz NOT NULL,
  due_tz text NOT NULL,
  published_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (issuer_tenant_id, issuer_solicitation_id)
);
CREATE INDEX IF NOT EXISTS shsol_public ON bidboard_shared.shared_solicitation (visibility, due_at)
  WHERE status = 'issued';

CREATE TABLE IF NOT EXISTS bidboard_shared.shared_solicitation_invitation (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  solicitation_id uuid NOT NULL REFERENCES bidboard_shared.shared_solicitation(id),
  issuer_tenant_id uuid NOT NULL,
  package_ref uuid,
  package_name text,
  invitee_tenant_id uuid,
  invitee_email text,
  invitee_firm_name text NOT NULL,
  guest_token_id uuid,
  status text NOT NULL DEFAULT 'sent'
    CHECK (status IN ('sent','delivered','viewed','intent_to_bid','declined','submitted',
                      'revised','awarded','rejected','withdrawn','no_response')),
  nda_signed_at timestamptz,
  sent_at timestamptz NOT NULL DEFAULT now(),
  viewed_at timestamptz,
  intent_at timestamptz,
  declined_reason_code text,
  revoked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  CHECK (invitee_tenant_id IS NOT NULL OR invitee_email IS NOT NULL)
);
CREATE UNIQUE INDEX IF NOT EXISTS shinv_unique ON bidboard_shared.shared_solicitation_invitation
  (solicitation_id, COALESCE(package_ref, '00000000-0000-0000-0000-000000000000'::uuid),
   COALESCE(invitee_tenant_id::text, invitee_email)) WHERE revoked_at IS NULL;

CREATE TABLE IF NOT EXISTS bidboard_shared.shared_addendum (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  solicitation_id uuid NOT NULL REFERENCES bidboard_shared.shared_solicitation(id),
  issuer_tenant_id uuid NOT NULL,
  addendum_no integer NOT NULL,
  title text NOT NULL,
  summary text,
  affected_package_refs uuid[] NOT NULL DEFAULT '{}',
  document_manifest jsonb NOT NULL DEFAULT '[]',
  new_due_at timestamptz,
  new_due_tz text,
  ack_required boolean NOT NULL DEFAULT true,
  published_at timestamptz NOT NULL DEFAULT now(),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (solicitation_id, addendum_no),
  CHECK (new_due_at IS NULL OR new_due_tz IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS bidboard_shared.shared_addendum_ack (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  shared_addendum_id uuid NOT NULL REFERENCES bidboard_shared.shared_addendum(id),
  invitation_id uuid NOT NULL REFERENCES bidboard_shared.shared_solicitation_invitation(id),
  issuer_tenant_id uuid NOT NULL,
  bidder_tenant_id uuid,
  bidder_guest_id uuid,
  acknowledged_at timestamptz NOT NULL DEFAULT now(),
  acknowledged_by_ref uuid NOT NULL,
  UNIQUE (shared_addendum_id, invitation_id)
);

CREATE TABLE IF NOT EXISTS bidboard_shared.shared_question (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  solicitation_id uuid NOT NULL REFERENCES bidboard_shared.shared_solicitation(id),
  issuer_tenant_id uuid NOT NULL,
  package_ref uuid,
  asker_tenant_id uuid,
  asker_guest_id uuid,
  question_no integer NOT NULL,
  question_text text NOT NULL,
  asked_at timestamptz NOT NULL DEFAULT now(),
  status text NOT NULL DEFAULT 'received'
    CHECK (status IN ('received','assigned','drafted','approved','answered','published','withdrawn','duplicate')),
  answer_text text,
  answered_at timestamptz,
  published_at timestamptz,
  answered_in_addendum_id uuid REFERENCES bidboard_shared.shared_addendum(id),
  duplicate_of uuid REFERENCES bidboard_shared.shared_question(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  UNIQUE (solicitation_id, question_no),
  CHECK (asker_tenant_id IS NOT NULL OR asker_guest_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS bidboard_shared.guest_token (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  issuer_tenant_id uuid NOT NULL,
  invitation_id uuid REFERENCES bidboard_shared.shared_solicitation_invitation(id),
  email text NOT NULL,
  role text NOT NULL CHECK (role IN ('guest_bidder','guest_viewer')),
  scope jsonb NOT NULL,
  link_token_hash text NOT NULL UNIQUE,
  link_expires_at timestamptz NOT NULL,
  link_used_at timestamptz,
  session_token_hash text UNIQUE,
  session_expires_at timestamptz,
  device_hash text,
  last_used_at timestamptz,
  revoked_at timestamptz,
  revoked_by_ref uuid,
  claimed_tenant_id uuid,
  claimed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS bidboard_shared.submission_delivery (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  solicitation_id uuid NOT NULL REFERENCES bidboard_shared.shared_solicitation(id),
  invitation_id uuid REFERENCES bidboard_shared.shared_solicitation_invitation(id),
  package_ref uuid,
  issuer_tenant_id uuid NOT NULL,
  bidder_tenant_id uuid,
  bidder_guest_id uuid,
  bidder_display_name text NOT NULL,
  status text NOT NULL DEFAULT 'delivered'
    CHECK (status IN ('delivered','late_held','opened','withdrawn','superseded','rejected_late')),
  submission_hash text NOT NULL,
  payload_s3_key text NOT NULL,
  encrypted_data_key text NOT NULL,
  submitted_at timestamptz NOT NULL,
  late boolean NOT NULL DEFAULT false,
  seal_until timestamptz,
  opened_at timestamptz,
  opened_by_ref uuid,
  superseded_by uuid REFERENCES bidboard_shared.submission_delivery(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (bidder_tenant_id IS NOT NULL OR bidder_guest_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS bidboard_shared.share_grant (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  grantor_tenant_id uuid NOT NULL,
  grantee_tenant_id uuid,
  grantee_guest_id uuid,
  resource_type text NOT NULL CHECK (resource_type IN ('solicitation','package','document','leveling_summary','award_signal','project_status')),
  resource_id uuid NOT NULL,
  scope text[] NOT NULL CHECK (scope <@ ARRAY['read','acknowledge','comment','download']::text[]),
  expires_at timestamptz,
  revoked_at timestamptz,
  created_by_ref uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (grantee_tenant_id IS NOT NULL OR grantee_guest_id IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS grant_grantee ON bidboard_shared.share_grant (grantee_tenant_id, resource_type, resource_id)
  WHERE revoked_at IS NULL;

-- RLS enable + force
ALTER TABLE bidboard_shared.shared_solicitation ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_solicitation FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_solicitation_invitation ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_solicitation_invitation FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_addendum ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_addendum FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_addendum_ack ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_addendum_ack FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_question ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.shared_question FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.guest_token ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.guest_token FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.submission_delivery ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.submission_delivery FORCE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.share_grant ENABLE ROW LEVEL SECURITY;
ALTER TABLE bidboard_shared.share_grant FORCE ROW LEVEL SECURITY;

CREATE OR REPLACE FUNCTION bidboard_shared.is_invited(p_solicitation uuid) RETURNS boolean
  LANGUAGE sql STABLE SECURITY DEFINER SET search_path = bidboard_shared, pg_temp AS $$
  SELECT EXISTS (
    SELECT 1 FROM bidboard_shared.shared_solicitation_invitation i
    WHERE i.solicitation_id = p_solicitation AND i.revoked_at IS NULL
      AND (i.invitee_tenant_id = bidboard_shared.current_tenant()
           OR i.guest_token_id = bidboard_shared.current_guest()))
$$;

DROP POLICY IF EXISTS sol_issuer ON bidboard_shared.shared_solicitation;
CREATE POLICY sol_issuer ON bidboard_shared.shared_solicitation FOR SELECT
  USING (issuer_tenant_id = bidboard_shared.current_tenant());
DROP POLICY IF EXISTS sol_invited ON bidboard_shared.shared_solicitation;
CREATE POLICY sol_invited ON bidboard_shared.shared_solicitation FOR SELECT
  USING (bidboard_shared.is_invited(id));
DROP POLICY IF EXISTS sol_public ON bidboard_shared.shared_solicitation;
CREATE POLICY sol_public ON bidboard_shared.shared_solicitation FOR SELECT
  USING (visibility = 'public' AND bidboard_shared.current_tenant() IS NOT NULL);

DROP POLICY IF EXISTS inv_issuer ON bidboard_shared.shared_solicitation_invitation;
CREATE POLICY inv_issuer ON bidboard_shared.shared_solicitation_invitation FOR SELECT
  USING (issuer_tenant_id = bidboard_shared.current_tenant());
DROP POLICY IF EXISTS inv_self ON bidboard_shared.shared_solicitation_invitation;
CREATE POLICY inv_self ON bidboard_shared.shared_solicitation_invitation FOR SELECT
  USING (revoked_at IS NULL AND (invitee_tenant_id = bidboard_shared.current_tenant()
                                 OR guest_token_id = bidboard_shared.current_guest()));

DROP POLICY IF EXISTS add_issuer ON bidboard_shared.shared_addendum;
CREATE POLICY add_issuer ON bidboard_shared.shared_addendum FOR SELECT
  USING (issuer_tenant_id = bidboard_shared.current_tenant());
DROP POLICY IF EXISTS add_invited ON bidboard_shared.shared_addendum;
CREATE POLICY add_invited ON bidboard_shared.shared_addendum FOR SELECT
  USING (bidboard_shared.is_invited(solicitation_id));

DROP POLICY IF EXISTS ack_issuer ON bidboard_shared.shared_addendum_ack;
CREATE POLICY ack_issuer ON bidboard_shared.shared_addendum_ack FOR SELECT
  USING (issuer_tenant_id = bidboard_shared.current_tenant());
DROP POLICY IF EXISTS ack_self ON bidboard_shared.shared_addendum_ack;
CREATE POLICY ack_self ON bidboard_shared.shared_addendum_ack FOR SELECT
  USING (bidder_tenant_id = bidboard_shared.current_tenant() OR bidder_guest_id = bidboard_shared.current_guest());

DROP POLICY IF EXISTS q_issuer ON bidboard_shared.shared_question;
CREATE POLICY q_issuer ON bidboard_shared.shared_question FOR SELECT
  USING (issuer_tenant_id = bidboard_shared.current_tenant());
DROP POLICY IF EXISTS q_asker ON bidboard_shared.shared_question;
CREATE POLICY q_asker ON bidboard_shared.shared_question FOR SELECT
  USING (asker_tenant_id = bidboard_shared.current_tenant() OR asker_guest_id = bidboard_shared.current_guest());
DROP POLICY IF EXISTS q_published ON bidboard_shared.shared_question;
CREATE POLICY q_published ON bidboard_shared.shared_question FOR SELECT
  USING (published_at IS NOT NULL AND bidboard_shared.is_invited(solicitation_id));

DROP POLICY IF EXISTS del_bidder ON bidboard_shared.submission_delivery;
CREATE POLICY del_bidder ON bidboard_shared.submission_delivery FOR SELECT
  USING (bidder_tenant_id = bidboard_shared.current_tenant() OR bidder_guest_id = bidboard_shared.current_guest());
DROP POLICY IF EXISTS del_issuer ON bidboard_shared.submission_delivery;
CREATE POLICY del_issuer ON bidboard_shared.submission_delivery FOR SELECT
  USING (issuer_tenant_id = bidboard_shared.current_tenant());

DROP POLICY IF EXISTS grant_parties ON bidboard_shared.share_grant;
CREATE POLICY grant_parties ON bidboard_shared.share_grant FOR SELECT
  USING (grantor_tenant_id = bidboard_shared.current_tenant()
      OR (revoked_at IS NULL AND (expires_at IS NULL OR expires_at > now())
          AND (grantee_tenant_id = bidboard_shared.current_tenant()
               OR grantee_guest_id = bidboard_shared.current_guest())));

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_sharing_fn') THEN
    GRANT USAGE ON SCHEMA bidboard_shared TO bidding_sharing_fn;
    GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA bidboard_shared TO bidding_sharing_fn;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_app') THEN
    GRANT USAGE ON SCHEMA bidboard_shared TO bidding_app;
    GRANT SELECT ON ALL TABLES IN SCHEMA bidboard_shared TO bidding_app;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_worker') THEN
    GRANT USAGE ON SCHEMA bidboard_shared TO bidding_worker;
    GRANT SELECT ON ALL TABLES IN SCHEMA bidboard_shared TO bidding_worker;
  END IF;
END $$;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bidding_sharing_fn') THEN
    BEGIN
      ALTER FUNCTION bidboard_shared.is_invited(uuid) OWNER TO bidding_sharing_fn;
    EXCEPTION WHEN insufficient_privilege THEN
      NULL;
    END;
  END IF;
END $$;