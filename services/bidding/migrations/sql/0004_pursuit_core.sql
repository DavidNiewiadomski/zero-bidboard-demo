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

