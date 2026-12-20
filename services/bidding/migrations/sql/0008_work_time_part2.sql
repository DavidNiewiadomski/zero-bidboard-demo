CREATE TABLE task (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  opportunity_id uuid REFERENCES opportunity(id),
  title text NOT NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','cancelled')),
  assignee_user_id uuid,
  due_at timestamptz,
  due_tz text,
  CHECK (due_at IS NULL OR due_tz IS NOT NULL)
);
CREATE INDEX task_opp ON task (tenant_id, opportunity_id, status);

CREATE TABLE activity (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  opportunity_id uuid NOT NULL REFERENCES opportunity(id),
  activity_type text NOT NULL,
  summary text NOT NULL,
  payload jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX activity_opp ON activity (tenant_id, opportunity_id, created_at DESC);

CREATE TABLE notification (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  user_id uuid NOT NULL,
  channel text NOT NULL,
  status text NOT NULL DEFAULT 'pending',
  payload jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX notification_user ON notification (tenant_id, user_id, status);

CREATE TABLE saved_view (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  created_by uuid,
  row_version integer NOT NULL DEFAULT 1,
  owner_user_id uuid,
  scope text NOT NULL CHECK (scope IN ('personal','team','role','org')),
  role_key text,
  name text NOT NULL,
  layout text NOT NULL CHECK (layout IN ('table','board','calendar','timeline','map')),
  filters jsonb NOT NULL DEFAULT '{}',
  sort jsonb NOT NULL DEFAULT '[]',
  group_by text,
  collapsed_groups jsonb NOT NULL DEFAULT '[]',
  columns jsonb NOT NULL DEFAULT '[]',
  density text NOT NULL DEFAULT 'default',
  persona text,
  is_default boolean NOT NULL DEFAULT false,
  schema_version integer NOT NULL DEFAULT 1
);
CREATE INDEX saved_view_owner ON saved_view (tenant_id, owner_user_id);
