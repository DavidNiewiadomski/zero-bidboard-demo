-- Touch triggers for mutable tables (append-only tables excluded).

DO $$
DECLARE t text;
BEGIN
  FOR t IN
    SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = current_schema() AND c.relkind = 'r'
      AND c.relname NOT IN ('audit_event','stage_transition','actor_ref_map','alembic_version')
      AND EXISTS (
        SELECT 1 FROM information_schema.columns col
        WHERE col.table_schema = current_schema() AND col.table_name = c.relname AND col.column_name = 'updated_at'
      )
      AND EXISTS (
        SELECT 1 FROM information_schema.columns col
        WHERE col.table_schema = current_schema() AND col.table_name = c.relname AND col.column_name = 'row_version'
      )
      AND NOT EXISTS (
        SELECT 1 FROM pg_trigger tr
        WHERE tr.tgrelid = c.oid AND tr.tgname = c.relname || '_touch'
      )
  LOOP
    EXECUTE format(
      'CREATE TRIGGER %I BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION touch_row()',
      t || '_touch', t
    );
  END LOOP;
END $$;

-- RLS backstop (spec §5.6 item 21). Uses bidboard_shared.current_tenant().

DO $$
DECLARE t text;
BEGIN
  FOR t IN
    SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = current_schema() AND c.relkind IN ('r','p') AND NOT c.relispartition
      AND c.relname <> 'alembic_version'
      AND EXISTS (
        SELECT 1 FROM information_schema.columns col
        WHERE col.table_schema = current_schema() AND col.table_name = c.relname AND col.column_name = 'tenant_id'
      )
  LOOP
  BEGIN
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format(
      'CREATE POLICY tenant_backstop ON %I USING (tenant_id = bidboard_shared.current_tenant())'
      ' WITH CHECK (tenant_id = bidboard_shared.current_tenant())', t
    );
  EXCEPTION WHEN duplicate_object THEN
    NULL;
  END;
  END LOOP;
END $$;