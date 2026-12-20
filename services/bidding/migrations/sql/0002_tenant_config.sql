-- Config tables (spec §5.7 identity and configuration).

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
  rules jsonb NOT NULL DEFAULT '{}',
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','locked','retired')),
  is_system boolean NOT NULL DEFAULT false,
  copied_from_id uuid REFERENCES rule_profile(id),
  UNIQUE (tenant_id, name, version)
);

CREATE TABLE membership (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  user_id uuid NOT NULL,
  roles text[] NOT NULL,
  persona text NOT NULL,
  personas_allowed text[] NOT NULL DEFAULT '{}',
  supplier_segment text,
  pricing_access text NOT NULL DEFAULT 'none' CHECK (pricing_access IN ('none','assigned','all')),
  margin_permission boolean NOT NULL DEFAULT false,
  waiver_permission boolean NOT NULL DEFAULT false,
  submit_permission boolean NOT NULL DEFAULT true,
  approval_limit numeric(14,2),
  leveling_edit boolean NOT NULL DEFAULT false,
  opening_run boolean NOT NULL DEFAULT false,
  intake_clip boolean NOT NULL DEFAULT true,
  weekly_hours numeric(6,2) DEFAULT 40,
  preferences jsonb NOT NULL DEFAULT '{}',
  mfa_required boolean,
  active boolean NOT NULL DEFAULT true,
  default_view_id uuid,
  timezone text,
  UNIQUE (tenant_id, user_id)
);
CREATE INDEX membership_roles_gin ON membership USING gin (roles);

CREATE TABLE org_settings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended','closing','closed')),
  org_firm_id uuid,
  default_persona text NOT NULL DEFAULT 'general_contractor',
  personas_enabled text[] NOT NULL DEFAULT '{general_contractor}',
  bid_inbox_address text NOT NULL DEFAULT 'bids@example.invalid',
  inbox_secret_arn text,
  timezone text NOT NULL DEFAULT 'America/New_York',
  default_due_time time NOT NULL DEFAULT '17:00',
  working_hours jsonb NOT NULL DEFAULT '{}',
  quiet_hours jsonb NOT NULL DEFAULT '{}',
  default_validity_days integer DEFAULT 30,
  retention_years integer NOT NULL DEFAULT 7,
  addendum_gate_mode text NOT NULL DEFAULT 'hard' CHECK (addendum_gate_mode IN ('hard','soft')),
  freeze_minutes_before_due integer NOT NULL DEFAULT 30,
  auto_merge_threshold numeric(4,3) DEFAULT 0.950,
  score_profile_ids jsonb NOT NULL DEFAULT '{}',
  notification_defaults jsonb NOT NULL DEFAULT '{}',
  feature_flags jsonb NOT NULL DEFAULT '{}',
  estimator_visibility text NOT NULL DEFAULT 'assigned_plus_triage',
  estimated_value_requires_pricing boolean NOT NULL DEFAULT false,
  separation_of_duties boolean NOT NULL DEFAULT true,
  retention_policy jsonb NOT NULL DEFAULT '{}',
  settings jsonb NOT NULL DEFAULT '{}'
);

CREATE TABLE persona_lens (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  persona text NOT NULL,
  tabs jsonb NOT NULL DEFAULT '[]',
  default_columns jsonb NOT NULL DEFAULT '[]',
  home_widgets jsonb NOT NULL DEFAULT '[]',
  kpi_tiles jsonb NOT NULL DEFAULT '[]',
  terminology jsonb NOT NULL DEFAULT '{}',
  notification_defaults jsonb NOT NULL DEFAULT '{}',
  UNIQUE (tenant_id, persona)
);

CREATE TABLE stage_config (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  persona text NOT NULL,
  pipeline_kind text NOT NULL,
  stage_key text NOT NULL,
  label text NOT NULL,
  state_category text NOT NULL CHECK (state_category IN ('open','won','lost','declined','other')),
  color text,
  sort integer NOT NULL DEFAULT 0,
  stale_after_days integer,
  gate_mode text NOT NULL DEFAULT 'off' CHECK (gate_mode IN ('hard','soft','off')),
  UNIQUE (tenant_id, persona, pipeline_kind, stage_key)
);

CREATE TABLE reason_code (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  group_key text NOT NULL,
  code text NOT NULL,
  label text NOT NULL,
  applies_to_result text[] NOT NULL DEFAULT '{}',
  sort integer NOT NULL DEFAULT 0,
  active boolean NOT NULL DEFAULT true,
  is_system boolean NOT NULL DEFAULT false,
  UNIQUE (tenant_id, group_key, code)
);

CREATE TABLE tag (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  name text NOT NULL,
  color text,
  archived boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX tag_name_lower ON tag (tenant_id, lower(name));

CREATE TABLE custom_field (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  key text NOT NULL,
  label text NOT NULL,
  field_type text NOT NULL,
  options jsonb NOT NULL DEFAULT '[]',
  required_at_stage text,
  persona text,
  sort integer NOT NULL DEFAULT 0,
  archived boolean NOT NULL DEFAULT false,
  UNIQUE (tenant_id, key)
);

CREATE TABLE template (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  kind text NOT NULL,
  name text NOT NULL,
  persona text,
  version integer NOT NULL DEFAULT 1,
  status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published','retired')),
  body_s3_key text,
  merge_fields text[] NOT NULL DEFAULT '{}',
  content jsonb NOT NULL DEFAULT '{}',
  UNIQUE (tenant_id, kind, name, version)
);

CREATE TABLE scorecard_profile (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  key text NOT NULL,
  version integer NOT NULL DEFAULT 1,
  name text NOT NULL,
  persona text NOT NULL,
  status text NOT NULL DEFAULT 'active',
  criteria jsonb NOT NULL DEFAULT '[]',
  UNIQUE (tenant_id, key, version)
);

CREATE TABLE scorecard_criterion (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  profile_id uuid NOT NULL REFERENCES scorecard_profile(id),
  criterion_key text NOT NULL,
  label text NOT NULL,
  weight numeric(7,4) NOT NULL DEFAULT 0,
  sort integer NOT NULL DEFAULT 0,
  UNIQUE (tenant_id, profile_id, criterion_key)
);