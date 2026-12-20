# REPO-MAPPING — spec §17.2 to bootstrap repo

Maps the **proposed default directory tree** (spec §17.2) to this repository. Where bootstrap diverges, **repo wins** for local work; reconcile when merging into Zero RFI Labs monorepo.

## Top-level layout

| Spec §17.2 | Repo path | Status | Notes |
|---|---|---|---|
| `services/bidding/` | `services/bidding/` | Scaffolded | BB-002 adds `pyproject.toml`, app factory |
| `apps/bidboard-ui/` | `apps/bidboard-ui/` | Scaffolded | BB-014 adds Vite/React |
| `infra/bidding/` | `infra/bidding/` | Scaffolded | BB-013 CDK/Copilot |
| `docs/bidboard/` | `docs/bidboard/` | Active | Spec + inspection docs |
| `.cursor/rules/` | `.cursor/rules/` | Done | §17.8 on `main` |
| `.github/workflows/` | `.github/workflows/` | Placeholder | BB-003 |

## Bootstrap-only packages (not in §17.2)

| Path | Purpose |
|---|---|
| `packages/zero_blocks_shim/` | Auth middleware, `TenantContext`, logging stubs for FastAPI |
| `packages/types-shim/` | Minimal TS types until `@zero/types` |
| `packages/ui-shim/` | Minimal React primitives until `@zero/ui` |
| `infra/mocks/mock-origin/` | Read-only Origin HTTP stub (BB-003) |
| `infra/mocks/mock-bedrock/` | Fixture LLM responses |
| `infra/mocks/mock-fz/` | Module registry + FZ project stubs |

## `services/bidding/` mapping

| Spec path | Repo path | BB ticket |
|---|---|---|
| `pyproject.toml`, `uv.lock` | same | BB-002 |
| `Dockerfile`, `docker-compose.yml` | same | BB-002, BB-003 |
| `alembic.ini`, `migrations/` | same | BB-005+ |
| `app/main.py`, `settings.py` | same | BB-002 |
| `app/api/v1/*.py` | same | BB-009+ |
| `app/domain/` | same | BB-007+ |
| `app/services/`, `repositories/`, `models/`, `schemas/` | same | BB-005+ |
| `app/security/policy.py` | same | BB-007 |
| `app/audit/chain.py` | same | BB-008 |
| `app/events/` | same | BB-010 |
| `app/clients/origin_client.py` | same | BB-045 (fake in tests from BB-003) |
| `app/workers/` | same | BB-002 stub, BB-049+ jobs |
| `openapi/bidding-v1.json` | same | BB-009 |
| `tests/unit|integration|security|contract|ai/` | same | Per ticket |
| `scripts/` | same | BB-009 `gen_openapi.py` |

## `apps/bidboard-ui/` mapping

| Spec path | Repo path | BB ticket |
|---|---|---|
| `src/module.tsx` | same | BB-014 |
| `src/routes/`, `src/features/` | same | BB-014+ |
| `src/api/` | same | Generated client BB-009 |
| `src/personas/` | same | BB-011 |
| `e2e/` | same | BB-043+ |

## Infrastructure

| Spec path | Repo path | BB ticket |
|---|---|---|
| `infra/bidding/cdk/` | same | BB-013 |
| `infra/bidding/copilot/bidding/` | same | BB-013 |
| `infra/bidding/copilot/bidding-worker/` | same | BB-013 |

## Conventions assumed (until `project-bridge` is available)

| Topic | Assumption |
|---|---|
| Python | 3.12+, `uv sync --frozen`, ruff with pinned `RUFF_VERSION` (set in BB-002) |
| API base | `/api/bidding/v1` (ALB path `/api/bidding/*`) |
| Module | slug `bidboard`, `base_path` `/fz-bidboard` |
| Tenancy | Schema-per-tenant; JWT `tenant_id` only via zero_blocks (shim) |
| Migrations | Alembic expand-contract; revisions per §5.13 |
| Tests | pytest; integration uses Compose Postgres 16 + Redis |
| Branch names | `ticket/BB-###` bootstrap; `bb/BB-###-slug` when using PR flow |

## Local runtime substitutes

| Production | Bootstrap | Config |
|---|---|---|
| RDS Postgres 16 | `postgres:16` compose | `DB_*` in `.env.example` (BB-002) |
| ElastiCache Redis | `redis:7` | `REDIS_URL` |
| S3 SSE-KMS | MinIO | `S3_ENDPOINT`, bucket `bidboard-local` |
| Cognito | JWT HS256 test issuer | `TEST_JWT_SECRET` (tests only) |
| Secrets Manager | env / `.env.example` | No secrets in git |
| SSM parameters | pydantic-settings defaults | Prefix `/zero/local/bidding/` |

## Deferred (sign-off or later tickets)

| Item | Reason | Ticket |
|---|---|---|
| `bidboard_shared` DDL | Platform sign-off §21.3 | BB-012 |
| `migrations/versions/0002_bidboard_shared_*` | Blocked on above | BB-012 |
| Real `zero_blocks` from CodeArtifact | No AWS auth in bootstrap | Replace when integrated |
| `zero-ci` reusable workflow SHA | No org access | BB-003 copies template from §18.2 |
| Module registry DB migration | Registry host unknown | BB-004 after owner answer |

## Layout verification

Required paths are listed in `docs/bidboard/repo-layout-manifest.txt`. CI/local check:

```bash
python -m unittest discover -s services/bidding/tests/contract -p 'test_repo_layout.py'
```