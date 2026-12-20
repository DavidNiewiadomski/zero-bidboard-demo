-- Run inside the tenant schema (alembic sets search_path = <tenant_schema>, bidboard_shared, public).
-- Requires extensions pgcrypto (gen_random_uuid on PG < 13 only) and pg_trgm, installed once per database.

-- Shared trigger functions
CREATE FUNCTION forbid_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'P0001'; END $$;

CREATE FUNCTION touch_row() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.updated_at := now(); NEW.row_version := OLD.row_version + 1; RETURN NEW; END $$;

-- 1. rule_profile
CREATE TABLE rule_profile (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  name text NOT NULL,
  owner_type text NOT NULL CHECK (owner_type IN ('public_low_bid','public_best_value','public_qbs',
                                                'private_competitive','private_negotiated','custom')),
  rules jsonb NOT NULL,                                     -- validated against the 5.10 JSON Schema
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','locked','retired')),
  is_system boolean NOT NULL DEFAULT false,
  copied_from_id uuid REFERENCES rule_profile(id),
  UNIQUE (tenant_id, name, version)
);

-- 2. firm: tenant-private view of any company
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

-- 4. procurement: owner's-rep grouping of solicitations for one owner project
CREATE TABLE procurement (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  title text NOT NULL,
  owner_firm_id uuid REFERENCES firm(id),
  rep_firm_id uuid REFERENCES firm(id),
  fz_project_id uuid, fz_program_id uuid, project_ref text,
  procurement_type text NOT NULL CHECK (procurement_type IN ('public','private')),
  delivery_method text,
  rule_profile_id uuid REFERENCES rule_profile(id),
  funding_source text,
  estimated_budget numeric(14,2), estimate_basis text, currency char(3) NOT NULL DEFAULT 'USD',
  target_award_date date, target_ntp_date date,
  approval_path jsonb NOT NULL DEFAULT '[]',                -- [{step, role, user_id|null, threshold_amount|null}]
  stage text NOT NULL DEFAULT 'need_definition',
  stage_entered_at timestamptz NOT NULL DEFAULT now(),
  skipped_stages jsonb NOT NULL DEFAULT '[]',               -- [{stage, reason, by, at}] marked not_applicable
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','on_hold','completed','cancelled')),
  confidentiality_level text NOT NULL DEFAULT 'standard' CHECK (confidentiality_level IN ('standard','restricted')),
  lead_user_id uuid
);
CREATE INDEX proc_stage ON procurement (tenant_id, status, stage) WHERE deleted_at IS NULL;

-- 5. opportunity_group: one real-world job reached through several invitations
CREATE TABLE opportunity_group (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  dedupe_key text NOT NULL,
  name text NOT NULL,
  canonical_opportunity_id uuid,                            -- FK added after opportunity
  auto_merged boolean NOT NULL DEFAULT false,
  merge_confidence numeric(4,3),
  merged_by uuid
);
CREATE INDEX og_key ON opportunity_group (tenant_id, dedupe_key);

-- 6. solicitation: issuer working copy (published to bidboard_shared.shared_solicitation)
CREATE TABLE solicitation (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  issuer_org_id uuid NOT NULL REFERENCES firm(id),         -- the org's own firm (or the owner it acts for)
  procurement_id uuid REFERENCES procurement(id),
  parent_solicitation_id uuid REFERENCES solicitation(id), -- step 2 of a two-step procurement
  opportunity_id uuid,                                      -- GC: the bid_out pursuit this package solicitation serves; FK below
  shared_solicitation_id uuid,                              -- soft ref to bidboard_shared once published
  solicitation_number text,
  title text NOT NULL,
  solicitation_type text NOT NULL,
  delivery_method text NOT NULL DEFAULT 'other',
  selection_method text,
  phase_step smallint NOT NULL DEFAULT 1 CHECK (phase_step IN (1,2)),
  visibility text NOT NULL DEFAULT 'invite_only' CHECK (visibility IN ('invite_only','network','public')),
  status text NOT NULL DEFAULT 'draft',
  rule_profile_id uuid REFERENCES rule_profile(id),
  rules_snapshot jsonb,                                     -- copy of rule_profile.rules frozen at issue
  sealed boolean NOT NULL DEFAULT false,                    -- copied from rules at issue
  nda_required boolean NOT NULL DEFAULT false,
  scope_summary text,
  csi_divisions text[] NOT NULL DEFAULT '{}',
  naics text[] NOT NULL DEFAULT '{}',
  location_text text, region text,
  estimated_value numeric(14,2), estimated_value_basis text, currency char(3) NOT NULL DEFAULT 'USD',
  release_at timestamptz,
  qa_deadline_at timestamptz,
  prebid_at timestamptz, prebid_mandatory boolean NOT NULL DEFAULT false, prebid_location text,
  due_at timestamptz, due_tz text, due_time_confirmed boolean NOT NULL DEFAULT true,
  validity_days integer CHECK (validity_days > 0),
  submission_method text CHECK (submission_method IN ('platform','sealed_paper','email','portal','other')),
  opening_type text CHECK (opening_type IN ('public','private')),
  contact_of_record_id uuid REFERENCES contact(id),
  origin_rfp_id uuid, origin_project_id integer, fz_project_id uuid,
  contract_form text, contract_type text,
  published_at timestamptz,
  CHECK (due_at IS NULL OR due_tz IS NOT NULL)
);
CREATE INDEX sol_due ON solicitation (tenant_id, status, due_at) WHERE deleted_at IS NULL;
CREATE INDEX sol_proc ON solicitation (tenant_id, procurement_id);
CREATE UNIQUE INDEX sol_dedupe ON solicitation (tenant_id, issuer_org_id, solicitation_number, phase_step)
  WHERE solicitation_number IS NOT NULL AND deleted_at IS NULL;

-- 7. opportunity: org-private pursuit (bid_out) or receiving side (bid_in)
CREATE TABLE opportunity (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  direction text NOT NULL CHECK (direction IN ('bid_out','bid_in')),
  persona text NOT NULL CHECK (persona IN ('subcontractor','general_contractor','supplier','owners_rep')),
  pipeline_kind text NOT NULL DEFAULT 'standard'
    CHECK (pipeline_kind IN ('standard','spec_pursuit','quote_fanout','package_buyout')),
  parent_opportunity_id uuid REFERENCES opportunity(id),
  linked_opportunity_id uuid REFERENCES opportunity(id),    -- supplier: spec_pursuit <-> quote_fanout on one project
  package_id uuid,                                          -- bid_in child: its package; FK below
  procurement_id uuid REFERENCES procurement(id),
  opportunity_group_id uuid REFERENCES opportunity_group(id),
  dedupe_key text,                                          -- see 5.12 rule 1
  name text NOT NULL,
  project_name text,
  solicitation_id uuid REFERENCES solicitation(id),         -- own solicitation (issuer working copy)
  shared_solicitation_id uuid,                              -- soft ref: someone else's published solicitation
  owner_firm_id uuid REFERENCES firm(id),
  architect_firm_id uuid REFERENCES firm(id),
  bid_to_firm_id uuid REFERENCES firm(id),                  -- who we answer to: GC for a sub, contractor for a supplier, owner for a GC
  source_channel text NOT NULL,                             -- invitation_channel enum
  source_ref text,                                          -- url, message id, feed key
  stage text NOT NULL DEFAULT 'inbox',
  state_category text NOT NULL DEFAULT 'open' CHECK (state_category IN ('open','won','lost','declined','other')),
  stage_entered_at timestamptz NOT NULL DEFAULT now(),
  intent text NOT NULL DEFAULT 'undecided' CHECK (intent IN ('undecided','will_bid','will_not_bid')),
  due_at timestamptz, due_tz text, due_time_confirmed boolean NOT NULL DEFAULT true,
  internal_due_at timestamptz,
  next_deadline_at timestamptz, next_deadline_kind text,    -- derived from deadline rows
  expected_award_at timestamptz,
  value_est_low numeric(14,2), value_est_high numeric(14,2), my_value numeric(14,2),
  currency char(3) NOT NULL DEFAULT 'USD',
  value_manual_override boolean NOT NULL DEFAULT false,
  delivery_method text,
  public_or_private text CHECK (public_or_private IN ('public','private')),
  address_line1 text, city text, region text, postal_code text, country char(2) NOT NULL DEFAULT 'US',
  location_text text, geo_lat numeric(9,6), geo_lng numeric(9,6),
  csi_codes text[] NOT NULL DEFAULT '{}',
  assigned_user_id uuid, second_look_user_id uuid,
  score numeric(5,2), score_band text, scorecard_run_id uuid,
  priority smallint NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  tags text[] NOT NULL DEFAULT '{}',
  custom_fields jsonb NOT NULL DEFAULT '{}',                -- {custom_field.key: value}, validated against custom_field
  origin_rfp_id uuid, origin_project_id integer, fz_project_id uuid,
  converted_at timestamptz,
  closed_at timestamptz,
  contractor_award_status text CHECK (contractor_award_status IN ('unknown','pending','awarded_to_contractor','lost_by_contractor','cancelled')),
  buyout_status text CHECK (buyout_status IN ('unknown','not_started','pending','bought_from_us','bought_elsewhere','partial')),
  confidential boolean NOT NULL DEFAULT false,
  sector text,                                              -- healthcare, education, industrial, ... (org-editable list)
  value_basis text CHECK (value_basis IN ('reported','range','estimated','manual')),
  competitive boolean NOT NULL DEFAULT true,                -- false for negotiated or sole-source work; excluded from win rate
  internal_due_manual boolean NOT NULL DEFAULT false,       -- true when a user overrode the computed internal deadline
  created_via_ai boolean NOT NULL DEFAULT false,            -- provenance (FR-INT-022); immutable after insert
  hold_until timestamptz, hold_reason text,                 -- POST /opportunities/{id}/hold
  merged_into_id uuid REFERENCES opportunity(id),           -- tombstone redirect after a duplicate merge
  archived_at timestamptz,
  settings_override jsonb NOT NULL DEFAULT '{}',            -- per-bid overrides of OrgSettings keys marked "per bid" (5.7.1)
  retention_until date,
  search_tsv tsvector GENERATED ALWAYS AS (
    to_tsvector('simple', coalesce(name,'') || ' ' || coalesce(project_name,'') || ' ' || coalesce(location_text,''))) STORED,
  CHECK (due_at IS NULL OR due_tz IS NOT NULL),
  CHECK (direction = 'bid_out' OR parent_opportunity_id IS NOT NULL OR procurement_id IS NOT NULL OR solicitation_id IS NOT NULL),
  CHECK ((state_category = 'open') = (closed_at IS NULL))
);
CREATE INDEX opp_board ON opportunity (tenant_id, state_category, stage, due_at) WHERE deleted_at IS NULL;
CREATE INDEX opp_mine ON opportunity (tenant_id, assigned_user_id, next_deadline_at) WHERE state_category = 'open' AND deleted_at IS NULL;
CREATE INDEX opp_group ON opportunity (tenant_id, opportunity_group_id) WHERE opportunity_group_id IS NOT NULL;
CREATE INDEX opp_parent ON opportunity (tenant_id, parent_opportunity_id) WHERE parent_opportunity_id IS NOT NULL;
CREATE INDEX opp_dedupe ON opportunity (tenant_id, dedupe_key) WHERE deleted_at IS NULL;
CREATE INDEX opp_origin ON opportunity (tenant_id, origin_rfp_id) WHERE origin_rfp_id IS NOT NULL;
CREATE INDEX opp_search ON opportunity USING gin (search_tsv);
CREATE INDEX opp_name_trgm ON opportunity USING gin (name gin_trgm_ops);
CREATE INDEX opp_tags ON opportunity USING gin (tags);
CREATE UNIQUE INDEX opp_origin_once ON opportunity (tenant_id, origin_rfp_id, direction)
  WHERE origin_rfp_id IS NOT NULL AND parent_opportunity_id IS NULL AND deleted_at IS NULL;

ALTER TABLE opportunity_group ADD CONSTRAINT og_canonical_fk FOREIGN KEY (canonical_opportunity_id) REFERENCES opportunity(id);
ALTER TABLE solicitation ADD CONSTRAINT sol_opp_fk FOREIGN KEY (opportunity_id) REFERENCES opportunity(id);

-- 8. package: trade scope or bid package (GC buyout, owner's-rep package)
CREATE TABLE package (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  solicitation_id uuid REFERENCES solicitation(id),
  opportunity_id uuid REFERENCES opportunity(id),           -- the bid_out parent (GC pursuit)
  package_no text,                                          -- e.g. '09A'
  name text NOT NULL,
  csi_codes text[] NOT NULL DEFAULT '{}',
  scope_sheet jsonb NOT NULL DEFAULT '{}',                  -- ScopeSheet shape (5.7.1)
  scope_sheet_version integer NOT NULL DEFAULT 1,
  scope_sheet_status text NOT NULL DEFAULT 'draft' CHECK (scope_sheet_status IN ('draft','issued','superseded')),
  drawing_refs jsonb NOT NULL DEFAULT '[]',                 -- [{document_version_id, sheet_number, page}]
  budget_amount numeric(14,2), estimate_amount numeric(14,2), currency char(3) NOT NULL DEFAULT 'USD',
  bond_required boolean NOT NULL DEFAULT false,
  long_lead boolean NOT NULL DEFAULT false,
  early_release boolean NOT NULL DEFAULT false,
  ffe_designation text CHECK (ffe_designation IN ('OFCI','OFOI','CFCI','CFOI')),
  invite_mode text NOT NULL DEFAULT 'invited' CHECK (invite_mode IN ('open','invited')),
  min_bidders smallint NOT NULL DEFAULT 3 CHECK (min_bidders >= 0), -- configurable coverage target
  stage text NOT NULL DEFAULT 'scope_defined',
  stage_entered_at timestamptz NOT NULL DEFAULT now(),
  due_at timestamptz, due_tz text,
  bid_form_id uuid,                                         -- FK added after bid_form
  carried_quote_id uuid,                                    -- vendor_quote carried; FK added after vendor_quote
  plug_amount numeric(14,2), plug_basis text,
  owner_user_id uuid,
  CHECK (solicitation_id IS NOT NULL OR opportunity_id IS NOT NULL),
  CHECK (due_at IS NULL OR due_tz IS NOT NULL)
);
CREATE INDEX pkg_opp ON package (tenant_id, opportunity_id) WHERE deleted_at IS NULL;
CREATE INDEX pkg_sol ON package (tenant_id, solicitation_id) WHERE deleted_at IS NULL;
ALTER TABLE opportunity ADD CONSTRAINT opp_pkg_fk FOREIGN KEY (package_id) REFERENCES package(id);
CREATE UNIQUE INDEX opp_one_child_per_pkg ON opportunity (tenant_id, package_id) WHERE package_id IS NOT NULL AND deleted_at IS NULL;

-- 9. invitation: one firm invited to one solicitation or package (sent) or one invite we received
CREATE TABLE invitation (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),  -- received: our pursuit; sent: the bid_in child
  solicitation_id uuid REFERENCES solicitation(id),
  package_id uuid REFERENCES package(id),
  direction_view text NOT NULL CHECK (direction_view IN ('received','sent')),
  invitee_firm_id uuid REFERENCES firm(id),                 -- sent: who we invited
  inviter_firm_id uuid REFERENCES firm(id),                 -- received: the GC, owner or contractor
  inviter_contact_id uuid REFERENCES contact(id),
  invitee_contact_id uuid REFERENCES contact(id),
  channel text NOT NULL,
  status text NOT NULL DEFAULT 'draft',
  intent text NOT NULL DEFAULT 'undecided' CHECK (intent IN ('undecided','will_bid','will_not_bid')),
  received_at timestamptz, sent_at timestamptz, delivered_at timestamptz, viewed_at timestamptz,
  intent_at timestamptz, submitted_at timestamptz,
  due_at timestamptz, due_tz text,
  csi_codes_invited text[] NOT NULL DEFAULT '{}',
  docs_link text, portal_link text, raw_source_s3_key text,
  prebid_at timestamptz, prebid_mandatory boolean NOT NULL DEFAULT false, prebid_attended boolean,
  rfi_due_at timestamptz,
  nda_required boolean NOT NULL DEFAULT false, nda_signed_at timestamptz,
  decline_reason_code text, declined_at timestamptz,
  stop_notices boolean NOT NULL DEFAULT false,              -- declined vendor opted out of further addenda
  shared_invitation_id uuid,                                -- soft ref: bidboard_shared.shared_solicitation_invitation
  guest_token_id uuid,                                      -- soft ref: bidboard_shared.guest_token
  duplicate_of uuid REFERENCES invitation(id),
  last_nudged_at timestamptz, nudge_count smallint NOT NULL DEFAULT 0,
  qualification_badge text CHECK (qualification_badge IN ('green','amber','red','unknown')),
  CHECK (direction_view <> 'sent' OR invitee_firm_id IS NOT NULL),
  CHECK (status <> 'declined' OR decline_reason_code IS NOT NULL),
  CHECK (due_at IS NULL OR due_tz IS NOT NULL)
);
CREATE INDEX inv_opp ON invitation (tenant_id, opportunity_id) WHERE deleted_at IS NULL;
CREATE INDEX inv_pkg_status ON invitation (tenant_id, package_id, status) WHERE deleted_at IS NULL;
CREATE UNIQUE INDEX inv_sent_once ON invitation (tenant_id, package_id, invitee_firm_id)
  WHERE direction_view = 'sent' AND package_id IS NOT NULL AND deleted_at IS NULL;

-- 10. document and document_version
CREATE TABLE document (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  deleted_at timestamptz, deleted_by uuid,
  opportunity_id uuid REFERENCES opportunity(id),
  solicitation_id uuid REFERENCES solicitation(id),
  package_id uuid REFERENCES package(id),
  kind text NOT NULL CHECK (kind IN ('spec','drawing','addendum','bid_form','itb','scope_sheet','quote','submittal',
                                     'contract','bond','insurance','correspondence','photo','geotech','wage_determination',
                                     'proposal','rfi','compliance_form','other')),
  title text NOT NULL,
  discipline text,
  csi_codes text[] NOT NULL DEFAULT '{}',
  current_version_id uuid,                                  -- FK added after document_version
  visibility text NOT NULL DEFAULT 'internal' CHECK (visibility IN ('internal','org_pair','all_bidders','issuer_only')),
  retention_class text NOT NULL DEFAULT 'bid_record',
  CHECK (opportunity_id IS NOT NULL OR solicitation_id IS NOT NULL)
);
CREATE INDEX doc_opp ON document (tenant_id, opportunity_id, kind) WHERE deleted_at IS NULL;

CREATE TABLE addendum (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  opportunity_id uuid REFERENCES opportunity(id),           -- receiving side
  solicitation_id uuid REFERENCES solicitation(id),         -- issuing side
  shared_addendum_id uuid,                                  -- soft ref
  addendum_no integer NOT NULL CHECK (addendum_no > 0),
  title text, summary text,
  summary_source text NOT NULL DEFAULT 'manual' CHECK (summary_source IN ('manual','ai','issuer')),
  issue_status text NOT NULL DEFAULT 'draft' CHECK (issue_status IN ('draft','in_review','published','withdrawn')),
  issued_at timestamptz, received_at timestamptz,
  source_channel text,
  impact text NOT NULL DEFAULT 'unclear',
  affected_package_ids uuid[] NOT NULL DEFAULT '{}',
  affected_csi text[] NOT NULL DEFAULT '{}',
  affected_sheets jsonb NOT NULL DEFAULT '[]',              -- [{sheet_number, spec_section, change_type: added|revised|deleted}]
  changes_bid_form boolean NOT NULL DEFAULT false,
  new_due_at timestamptz, new_due_tz text, due_changed boolean NOT NULL DEFAULT false,
  ack_required boolean NOT NULL DEFAULT true,
  diff_run_id uuid,
  label text,                                               -- display label, for example "Bulletin 3"
  changes_scope boolean NOT NULL DEFAULT false,
  detection_confidence numeric(4,3) CHECK (detection_confidence BETWEEN 0 AND 1),
  late boolean NOT NULL DEFAULT false,                      -- received inside the late-addendum threshold
  post_deadline boolean NOT NULL DEFAULT false,             -- received after due_at
  withdrawn_reason text,
  successor_addendum_id uuid REFERENCES addendum(id),
  dismissed_reason text,                                    -- detected item judged "not an addendum"

  CHECK ((opportunity_id IS NULL) <> (solicitation_id IS NULL)),
  CHECK (new_due_at IS NULL OR new_due_tz IS NOT NULL)
);
CREATE UNIQUE INDEX addendum_no_opp ON addendum (tenant_id, opportunity_id, addendum_no) WHERE opportunity_id IS NOT NULL;
CREATE UNIQUE INDEX addendum_no_sol ON addendum (tenant_id, solicitation_id, addendum_no) WHERE solicitation_id IS NOT NULL;

CREATE TABLE document_version (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1,
  document_id uuid NOT NULL REFERENCES document(id),
  version_no integer NOT NULL,
  status text NOT NULL DEFAULT 'uploading',                 -- document_version_status enum
  s3_key text,                                              -- {tenant_id}/bidboard/docs/{document_id}/{version_no}; null for link-only
  external_url text,                                        -- link-first plan-room reference
  rights_attested_by uuid, rights_attested_at timestamptz,  -- manual upload of a third-party plan set
  sha256 text, size_bytes bigint, mime_type text, page_count integer,
  revision_label text, issue_date date,
  supersedes_version_id uuid REFERENCES document_version(id),
  addendum_id uuid REFERENCES addendum(id),
  bridge_document_id uuid,                                  -- when uploaded through the Bridge flow
  UNIQUE (document_id, version_no),
  CHECK (s3_key IS NOT NULL OR external_url IS NOT NULL)
);
CREATE UNIQUE INDEX docver_sha ON document_version (tenant_id, document_id, sha256) WHERE sha256 IS NOT NULL;
ALTER TABLE document ADD CONSTRAINT doc_current_fk FOREIGN KEY (current_version_id) REFERENCES document_version(id);

-- 11. addendum_ack: receiving-side review and acknowledgment per addendum per responding opportunity
CREATE TABLE addendum_ack (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  addendum_id uuid NOT NULL REFERENCES addendum(id),
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),
  invitation_id uuid REFERENCES invitation(id),             -- per GC when one job came from several GCs
  status text NOT NULL DEFAULT 'detected'
    CHECK (status IN ('detected','received','reviewed','acknowledged_on_form','confirmed_in_submission')),
  review_result text CHECK (review_result IN ('priced','unaffected')),
  priced_in boolean GENERATED ALWAYS AS (review_result IS NOT DISTINCT FROM 'priced') STORED,
  on_form boolean GENERATED ALWAYS AS (status IN ('acknowledged_on_form','confirmed_in_submission')) STORED,
  affects_my_scope text NOT NULL DEFAULT 'unknown' CHECK (affects_my_scope IN ('yes','no','unknown')),
  vendor_quotes_reconfirmed boolean NOT NULL DEFAULT false,
  price_effect_amount numeric(14,2), currency char(3) NOT NULL DEFAULT 'USD',
  received_at timestamptz, reviewed_at timestamptz, reviewed_by uuid,
  acknowledged_at timestamptz, acknowledged_by uuid,
  confirmed_submission_id uuid,                             -- FK added after submission
  note text,
  CHECK (status NOT IN ('reviewed','acknowledged_on_form','confirmed_in_submission') OR review_result IS NOT NULL),
  CHECK (review_result <> 'unaffected' OR note IS NOT NULL)
);
CREATE UNIQUE INDEX ack_once ON addendum_ack (tenant_id, addendum_id, opportunity_id,
  COALESCE(invitation_id, '00000000-0000-0000-0000-000000000000'::uuid));

-- 12. response: shared shape for sub bid, GC bid, supplier quote, owner's-rep proposal
CREATE TABLE response (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),
  invitation_id uuid REFERENCES invitation(id),
  response_kind text NOT NULL,
  direction text NOT NULL CHECK (direction IN ('bid_out','bid_in')),
  bidder_firm_id uuid REFERENCES firm(id),                  -- own firm (bid_out) or the received bidder (bid_in)
  estimate_version_id uuid,                                 -- bid_out: estimate the price came from; FK below
  bid_form_response_id uuid,                                -- FK below
  revision_no integer NOT NULL DEFAULT 1 CHECK (revision_no >= 1),
  supersedes_response_id uuid REFERENCES response(id),
  status text NOT NULL DEFAULT 'draft',
  base_amount numeric(14,2), alternates_total numeric(14,2), total_with_alts numeric(14,2),
  currency char(3) NOT NULL DEFAULT 'USD',
  validity_days integer, valid_until timestamptz,
  lead_time_days integer, duration_days integer,
  bond_included boolean, bond_instrument_id uuid,           -- compliance_item.id of the bond
  addenda_acknowledged uuid[] NOT NULL DEFAULT '{}',        -- addendum ids acknowledged on this response
  verbal boolean NOT NULL DEFAULT false,
  received_at timestamptz, received_via text,               -- bid_in
  time_lock_until timestamptz,                              -- bid_out: scheduled release (late-bid protection)
  extraction_run_id uuid,
  notes text
);
CREATE UNIQUE INDEX resp_rev ON response (tenant_id, opportunity_id,
  COALESCE(invitation_id, '00000000-0000-0000-0000-000000000000'::uuid), revision_no);
CREATE INDEX resp_opp ON response (tenant_id, opportunity_id, status);

CREATE TABLE response_line (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  response_id uuid NOT NULL REFERENCES response(id) ON DELETE CASCADE,
  line_kind text NOT NULL,
  sort_order integer NOT NULL DEFAULT 0,
  bid_form_field_key text,
  alternate_no text,
  csi_code text, cost_code text,
  description text NOT NULL,
  quantity numeric(18,4), uom text,
  unit_price numeric(14,4),
  amount numeric(14,2),
  currency char(3) NOT NULL DEFAULT 'USD',
  included boolean,                                         -- tri-state for inclusion lines; null = unclear
  spec_tag text, manufacturer text, part_number text, lead_time_days integer,
  spec_compliance text CHECK (spec_compliance IN ('as_specified','approved_equal','alternate','unknown')),
  citation jsonb,                                           -- Citation shape (5.7.1)
  confidence numeric(4,3) CHECK (confidence BETWEEN 0 AND 1),
  CHECK (amount IS NOT NULL OR line_kind IN ('exclusion','qualification','clarification','assumption') OR included IS NOT NULL)
);
CREATE INDEX rl_resp ON response_line (tenant_id, response_id, sort_order);

-- 13. submission: immutable snapshot
CREATE TABLE submission (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  response_id uuid NOT NULL REFERENCES response(id),
  revision_no integer NOT NULL,
  submitted_at timestamptz NOT NULL DEFAULT now(),          -- server clock
  method text NOT NULL CHECK (method IN ('platform','email','portal','hand','verbal','guest')),
  snapshot jsonb NOT NULL,                                  -- SubmissionSnapshot shape (5.7.1)
  snapshot_s3_key text NOT NULL,                            -- Object Lock copy
  content_hash text NOT NULL,                               -- sha256 of canonical JSON of snapshot
  actor_ip inet, actor_user_agent text,
  receipt_number text NOT NULL,
  late boolean NOT NULL DEFAULT false,
  delivery_id uuid,                                         -- soft ref: bidboard_shared.submission_delivery
  UNIQUE (response_id, revision_no),
  UNIQUE (tenant_id, receipt_number)
);
CREATE TRIGGER submission_immutable BEFORE UPDATE OR DELETE ON submission
  FOR EACH ROW EXECUTE FUNCTION forbid_mutation();
ALTER TABLE addendum_ack ADD CONSTRAINT ack_sub_fk FOREIGN KEY (confirmed_submission_id) REFERENCES submission(id);

-- 14. vendor_quote and lines
CREATE TABLE vendor_quote (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),  -- primary bid; extra bids via quote_usage
  package_id uuid REFERENCES package(id),
  quote_request_id uuid,                                    -- FK in 5.7 (quote_request)
  vendor_firm_id uuid NOT NULL REFERENCES firm(id),
  vendor_contact_id uuid REFERENCES contact(id),
  quote_number text, revision_no integer NOT NULL DEFAULT 1,
  supersedes_id uuid REFERENCES vendor_quote(id),
  status text NOT NULL DEFAULT 'received',
  amount numeric(14,2), currency char(3) NOT NULL DEFAULT 'USD',
  received_at timestamptz NOT NULL DEFAULT now(), received_via text,
  valid_until timestamptz, hold_period_days integer, price_basis_date date,
  escalation_terms text CHECK (escalation_terms IN ('none','fixed_to_date','index_based','pass_through')),
  escalation_index_ref text, tariff_assumption text, origin_country char(2),
  lead_time_days integer, freight_terms text,
  fx_rate numeric(18,8), fx_rate_date date,                 -- set when a foreign-currency quote is selected
  covers_addenda integer[] NOT NULL DEFAULT '{}',
  exclusions jsonb NOT NULL DEFAULT '[]',                   -- [{text, citation|null}]
  qualifications jsonb NOT NULL DEFAULT '[]',               -- [{text, citation|null}]
  carried boolean NOT NULL DEFAULT false,                   -- "carried in estimate", never an award
  carried_by uuid, carried_at timestamptz,
  stale boolean NOT NULL DEFAULT false,                     -- addendum issued after covers_addenda
  stale_reason text,                                        -- for example addendum_{n}
  captured_by uuid,                                         -- user who logged a phone or verbal quote
  document_version_id uuid REFERENCES document_version(id),
  extraction_run_id uuid,
  late boolean NOT NULL DEFAULT false,
  CHECK (carried = false OR status IN ('carried','awarded'))
);
CREATE INDEX vq_opp ON vendor_quote (tenant_id, opportunity_id, package_id);
CREATE INDEX vq_expiry ON vendor_quote (tenant_id, valid_until) WHERE status IN ('received','under_review','clarification_requested','leveled','carried');
ALTER TABLE package ADD CONSTRAINT pkg_carried_fk FOREIGN KEY (carried_quote_id) REFERENCES vendor_quote(id);

-- 15. leveling
CREATE TABLE leveling_sheet (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),
  package_id uuid REFERENCES package(id),
  solicitation_id uuid REFERENCES solicitation(id),
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','leveled','locked','revised')),
  estimate_amount numeric(14,2), currency char(3) NOT NULL DEFAULT 'USD',
  locked_at timestamptz, locked_by uuid,
  UNIQUE (tenant_id, opportunity_id, package_id, version)
);
CREATE TABLE leveling_column (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  sheet_id uuid NOT NULL REFERENCES leveling_sheet(id) ON DELETE CASCADE,
  response_id uuid REFERENCES response(id),
  vendor_quote_id uuid REFERENCES vendor_quote(id),
  bidder_firm_id uuid REFERENCES firm(id),
  bidder_alias text,                                        -- 'Proposer A' when identity-blinded
  sort integer NOT NULL DEFAULT 0,
  total_bid numeric(14,2), total_leveled numeric(14,2), rank integer,
  variance_vs_estimate numeric(14,2), variance_vs_median numeric(14,2),
  CHECK (response_id IS NOT NULL OR vendor_quote_id IS NOT NULL)
);
CREATE TABLE leveling_row (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  sheet_id uuid NOT NULL REFERENCES leveling_sheet(id) ON DELETE CASCADE,
  scope_item_id uuid,                                       -- FK in 5.7 (scope_item)
  csi_code text, label text NOT NULL,
  row_kind text NOT NULL CHECK (row_kind IN ('base','alternate','unit_price','allowance','qualification')),
  sort integer NOT NULL DEFAULT 0
);
CREATE TABLE leveling_cell (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  sheet_id uuid NOT NULL REFERENCES leveling_sheet(id) ON DELETE CASCADE,
  row_id uuid NOT NULL REFERENCES leveling_row(id) ON DELETE CASCADE,
  column_id uuid NOT NULL REFERENCES leveling_column(id) ON DELETE CASCADE,
  state text NOT NULL DEFAULT 'no_response'
    CHECK (state IN ('priced','partial','included','excluded','by_others','not_priced','assumed','unclear','no_response','plug')),
  amount numeric(14,2),
  normalized_amount numeric(14,2),
  plug_amount numeric(14,2), plug_basis text, plug_source text,
  qualification_flag boolean NOT NULL DEFAULT false,
  source_response_line_id uuid REFERENCES response_line(id),
  citation jsonb, confidence numeric(4,3) CHECK (confidence BETWEEN 0 AND 1),
  ai_suggestion_id uuid,
  reviewed_by uuid, reviewed_at timestamptz,
  note text,
  UNIQUE (sheet_id, row_id, column_id),
  CHECK (state NOT IN ('no_response','included','excluded','by_others','not_priced','unclear') OR amount IS NULL),  -- silence and gaps never carry a bid number
  CHECK (state NOT IN ('priced','partial','assumed') OR amount IS NOT NULL),
  CHECK (state NOT IN ('partial','assumed','unclear') OR note IS NOT NULL),
  CHECK (state <> 'plug' OR (plug_amount IS NOT NULL AND plug_basis IS NOT NULL))
);

-- 16. outcome: required to close; amendments are new rows
CREATE TABLE outcome (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),
  is_current boolean NOT NULL DEFAULT true,
  supersedes_outcome_id uuid REFERENCES outcome(id),
  result text NOT NULL CHECK (result IN ('won','lost','no_bid','declined','withdrawn','cancelled','delayed','no_decision','rebid','other')),
  reason_codes text[] NOT NULL CHECK (cardinality(reason_codes) >= 1),
  reason_note text,
  winner_firm_id uuid REFERENCES firm(id),
  winning_amount numeric(14,2), my_amount numeric(14,2), delta_to_low numeric(14,2),
  my_rank integer, bidder_count integer,
  currency char(3) NOT NULL DEFAULT 'USD',
  source text CHECK (source IN ('issuer_told_us','public_tab','portal','award_radar','verbal','other')),
  source_confidence text CHECK (source_confidence IN ('confirmed','likely','rumor')),
  debrief_notes text,
  decided_at timestamptz NOT NULL DEFAULT now(),
  decided_by uuid NOT NULL
);
CREATE UNIQUE INDEX outcome_current ON outcome (tenant_id, opportunity_id) WHERE is_current;

-- Close guard: a non-open opportunity must have a current outcome (checked at commit).
CREATE FUNCTION require_outcome_on_close() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.state_category <> 'open' AND NOT EXISTS (
       SELECT 1 FROM outcome o WHERE o.opportunity_id = NEW.id AND o.is_current) THEN
    RAISE EXCEPTION 'reason_required' USING ERRCODE = 'P0001';
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER opp_close_needs_outcome AFTER INSERT OR UPDATE OF state_category ON opportunity
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION require_outcome_on_close();

-- 17. deadline: every dated obligation; source of reminders and the calendar
CREATE TABLE deadline (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  opportunity_id uuid REFERENCES opportunity(id),
  solicitation_id uuid REFERENCES solicitation(id),
  kind text NOT NULL,                                       -- deadline_kind enum
  entity_type text, entity_id uuid,                         -- e.g. vendor_quote for quote_validity
  at timestamptz NOT NULL,
  tz text NOT NULL,
  time_confirmed boolean NOT NULL DEFAULT true,
  mandatory boolean NOT NULL DEFAULT false,
  attended boolean,
  location text,
  source text NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','solicitation','addendum','intake','origin_feed','rule','system')),
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','met','missed','cancelled')),
  CHECK (opportunity_id IS NOT NULL OR solicitation_id IS NOT NULL)
);
CREATE UNIQUE INDEX deadline_once ON deadline (tenant_id, COALESCE(opportunity_id, solicitation_id), kind,
  COALESCE(entity_id, '00000000-0000-0000-0000-000000000000'::uuid)) WHERE status <> 'cancelled';
CREATE INDEX deadline_due ON deadline (tenant_id, status, at);

-- 18. stage_transition: history for cycle times and audit-friendly queries
CREATE TABLE stage_transition (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  entity_type text NOT NULL CHECK (entity_type IN ('opportunity','package','procurement','solicitation')),
  entity_id uuid NOT NULL,
  pipeline_kind text NOT NULL,
  from_stage text, to_stage text NOT NULL,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  actor_id uuid,
  reason_code text, note text,
  override_gate boolean NOT NULL DEFAULT false,
  seconds_in_prior_stage bigint
);
CREATE INDEX st_entity ON stage_transition (tenant_id, entity_type, entity_id, occurred_at);
CREATE TRIGGER stage_transition_immutable BEFORE UPDATE OR DELETE ON stage_transition
  FOR EACH ROW EXECUTE FUNCTION forbid_mutation();

-- 19. audit_event: append-only, hash-chained per tenant, partitioned by month
CREATE SEQUENCE audit_event_seq;
CREATE TABLE audit_event (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  seq bigint NOT NULL DEFAULT nextval('audit_event_seq'),
  occurred_at timestamptz NOT NULL DEFAULT now(),
  actor_kind text NOT NULL CHECK (actor_kind IN ('user','guest','system','ai')),
  actor_ref uuid,                                           -- pseudonymous; mapping in actor_ref_map
  actor_org_id uuid,
  action text NOT NULL,                                     -- '<resource>.<verb>', e.g. opportunity.stage_changed
  resource_type text NOT NULL, resource_id uuid,
  reason text,
  before jsonb, after jsonb,                                -- redacted (no money for pricing-masked viewers, no PII)
  ip inet, user_agent text, request_id text, trace_id text,
  prev_hash text NOT NULL,                                  -- 64 zero hex chars for the first row
  entry_hash text NOT NULL,                                 -- sha256(prev_hash || canonical_json(row without hashes))
  PRIMARY KEY (occurred_at, seq)
) PARTITION BY RANGE (occurred_at);
CREATE TABLE audit_event_default PARTITION OF audit_event DEFAULT;   -- monthly partitions created ahead by a job
CREATE INDEX audit_res ON audit_event (tenant_id, resource_type, resource_id, seq);
CREATE INDEX audit_seq ON audit_event (seq);
CREATE TRIGGER audit_event_immutable BEFORE UPDATE OR DELETE ON audit_event
  FOR EACH ROW EXECUTE FUNCTION forbid_mutation();

CREATE TABLE actor_ref_map (                                -- deletable identity mapping (right to delete)
  actor_ref uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid, guest_token_id uuid, display_name text, email text,
  erased_at timestamptz
);

-- 20. event_outbox: transactional outbox
CREATE TABLE event_outbox (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),            -- doubles as event_id
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  event_type text NOT NULL,                                 -- 'bid.stage_changed' ...
  schema_version integer NOT NULL DEFAULT 1,
  payload jsonb NOT NULL,                                   -- EventBridge detail; always contains tenant_id
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed')),
  published_at timestamptz, attempts integer NOT NULL DEFAULT 0, last_error text,
  CHECK (payload ? 'tenant_id')
);
CREATE INDEX outbox_pending ON event_outbox (created_at) WHERE status = 'pending';

-- 21. RLS backstop on every tenant table (the schema already isolates; this fails closed if search_path is wrong).
DO $$
DECLARE t text;
BEGIN
  FOR t IN SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = current_schema() AND c.relkind IN ('r','p') AND NOT c.relispartition LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('CREATE POLICY tenant_backstop ON %I USING (tenant_id = bidboard_shared.current_tenant())'
                   ' WITH CHECK (tenant_id = bidboard_shared.current_tenant())', t);
  END LOOP;
END $$;
