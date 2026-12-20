# zero_blocks_shim

Bootstrap stand-in for CodeArtifact `zero_blocks`. BB-002 wires FastAPI middleware here:

- JWT validation (test issuer in local dev)
- `TenantContext` (`tenant_id`, `user_id`, `role`)
- Structured logging hooks compatible with spec §17.3

Do not import platform secrets. Replace this package when integrating with the real monorepo.