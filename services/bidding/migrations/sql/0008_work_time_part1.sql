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

