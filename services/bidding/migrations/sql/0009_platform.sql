CREATE SEQUENCE IF NOT EXISTS audit_event_seq;

CREATE TABLE audit_event (
  id uuid NOT NULL DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  seq bigint NOT NULL DEFAULT nextval('audit_event_seq'),
  occurred_at timestamptz NOT NULL DEFAULT now(),
  actor_kind text NOT NULL CHECK (actor_kind IN ('user','guest','system','ai')),
  actor_ref uuid,
  actor_org_id uuid,
  action text NOT NULL,
  resource_type text NOT NULL,
  resource_id uuid,
  reason text,
  before jsonb,
  after jsonb,
  ip inet,
  user_agent text,
  request_id text,
  trace_id text,
  prev_hash text NOT NULL,
  entry_hash text NOT NULL,
  PRIMARY KEY (occurred_at, seq)
) PARTITION BY RANGE (occurred_at);

CREATE TABLE audit_event_default PARTITION OF audit_event DEFAULT;
CREATE INDEX audit_res ON audit_event (tenant_id, resource_type, resource_id, seq);
CREATE INDEX audit_seq ON audit_event (seq);
CREATE TRIGGER audit_event_immutable BEFORE UPDATE OR DELETE ON audit_event
  FOR EACH ROW EXECUTE FUNCTION forbid_mutation();

CREATE TABLE actor_ref_map (
  actor_ref uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  user_id uuid,
  guest_token_id uuid,
  display_name text,
  email text,
  erased_at timestamptz
);

CREATE TABLE event_outbox (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  event_type text NOT NULL,
  schema_version integer NOT NULL DEFAULT 1,
  payload jsonb NOT NULL,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','sent','failed')),
  published_at timestamptz,
  attempts integer NOT NULL DEFAULT 0,
  last_error text,
  CHECK (payload ? 'tenant_id')
);
CREATE INDEX outbox_pending ON event_outbox (created_at) WHERE status = 'pending';

CREATE TABLE idempotency_key (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  key_hash text NOT NULL,
  response_status integer NOT NULL,
  response_body jsonb NOT NULL,
  expires_at timestamptz NOT NULL,
  UNIQUE (tenant_id, key_hash)
);

CREATE TABLE consumed_event (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  event_id uuid NOT NULL,
  consumer_name text NOT NULL,
  UNIQUE (tenant_id, event_id, consumer_name)
);