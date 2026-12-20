# Zero Bid Board — bootstrap mode (fresh VM)

Date: 2026-12-19. Agent: BB bootstrap worker. Spec: `docs/bidboard/Zero-Bid-Board-Build-Spec.md` (v1.0).

## Assignment mode

This repository is **greenfield bootstrap**, not a clone of Zero RFI Labs GitHub. Kickoff prompt rules override spec repo-inspection where they conflict:

| Kickoff rule | Effect |
|---|---|
| Repo at `/agent/zero-bidboard`, `git init` on `main` | Done; no remote, no push, no PR |
| Local substitutes behind interfaces | Postgres 16, Redis, MinIO, shims, fakes (below) |
| Directory tree from spec §17.2 | Scaffold empty tree in BB-001; conventions in `REPO-MAPPING.md` |
| §17.8 rules in `.cursor/rules/` | Committed on `main` before other code |

## Spec sections read (selective, in order)

| Section | Takeaways for bootstrap |
|---|---|
| Front matter + Cursor usage | Names binding; repo inspection normally required; build order §20; sources of truth §5/11/12/13/15/20 |
| §1 Purpose & scope | Bridge module; four ICPs; one schema; Origin read-only; goals/non-goals/principles |
| §3 Architecture | Module `bidboard`, `/fz-bidboard`, API `/api/bidding/*`; `bidding` + `bidding-worker`; zero_blocks; schema-per-tenant + `bidboard_shared` |
| §4 Tenancy & security | JWT-only `tenant_id`/`role`; no body/header tenant override; `search_path` tenant + shared; RLS fail-closed |
| §5.1 Conventions | UUIDv7, money numeric, timestamptz + `due_tz`, optimistic `row_version`, RLS on all tenant tables |
| §5.12 Cross-cutting rules | Dedupe, immutability, silence≠zero, close needs reason, Origin refs read-only |
| §5.13 Migration order | Revisions 0001–0012 + shared 0001; Phase 0 subset; seed natural keys |
| §17 Repo rules | §17.1–17.8; DoD §17.6; prohibitions §17.7; proposed tree §17.2 |
| §20.1 Ticket format | AC → automated tests; inherits 17.6 |
| §20.7 First 10 tickets | BB-001 … BB-011 then BB-017 |
| BB-001 ticket | Docs: `00-repo-inspection.md`, `REPO-MAPPING.md`; no code besides docs (adapted below) |

Not loaded in full: §2 personas, §5.2–5.11 DDL, §6–16, §11 FR catalog (only BB-001 / cited AC).

## Fixed product decisions (kickoff)

| Decision | Value |
|---|---|
| Bridge module slug | `bidboard` |
| Module display name | FZ Bid Board (tab: Bid Board) |
| Frontend base path | `/fz-bidboard` |
| API prefix | `/api/bidding/v1` |
| Tenancy | Schema-per-tenant Postgres; `bidboard_shared` deferred until sign-off (§21.3) |
| Tenant identity | Cognito JWT `tenant_id` only (shim validates in bootstrap) |
| Origin | Read-only `OriginClient` allowlist; fakes in tests |
| Branch naming (when PRs exist) | `bb/BB-###-slug` per §17.4; bootstrap tickets use `ticket/BB-001` locally |

## Local substitutes (interfaces + fakes)

Production uses AWS (RDS, ElastiCache, S3, Cognito, Bedrock, EventBridge, SQS). Bootstrap maps each to local or shim:

| Production seam | Bootstrap substitute | Location (planned) |
|---|---|---|
| `zero_blocks` (auth, tenant, logging, OTel) | `packages/zero_blocks_shim/` | Thin FastAPI middleware: JWT decode test keys, `TenantContext`, structlog-style events |
| `@zero/ui`, `@zero/types`, `@zero/auth-sdk` | `packages/ui-shim/` + `packages/types-shim/` | Minimal React shell for module mount tests (BB-014+) |
| Postgres 16 (RDS) | Docker `postgres:16` | `services/bidding/docker-compose.yml` |
| Redis (ElastiCache) | Docker `redis:7` | Same compose file |
| S3 documents | MinIO | Compose `minio` + `mock_s3` client implementing presign interface |
| Cognito JWT | `tests/fixtures/jwt.py` + shim verifier | HS256 dev keys only; never in prod paths |
| Origin internal API | `mock-origin` FastAPI | Read-only fixtures; writes return 405 |
| Bedrock | `mock-bedrock` | Fixture JSON with citation/confidence |
| FZ projects / module registry | `mock-fz` | `list_my_modules`, stub project UUIDs |
| Collaborate, mail, SMS | `fakes/` in `services/bidding/tests` | Interface protocols in `app/clients/` |
| EventBridge / SQS | localstack or in-memory outbox in unit tests | BB-003 scope |
| SSM / Secrets Manager | `.env.example` + pydantic-settings | No real secrets; startup checks in BB-002 |

Rule: **all external I/O goes through injectable clients**; CI and local dev never call real Origin, Bedrock, or Attio.

## Repo inspection outcome (bootstrap)

§17.1 item 1 expects the Zero RFI Labs monorepo. **Not available on this VM.** Findings:

| §17.1 item | Bootstrap decision |
|---|---|
| 1 Inspect GitHub repo | **Scaffold new** per §17.2; record gaps vs platform doc in `00-repo-inspection.md` |
| 2 Match `project-bridge` | **Emulate** layout from spec §17.2–17.3 until a real repo is cloned |
| 3 `bidding` service exists? | **No** — greenfield under `services/bidding/` |
| 4 Module registry | **mock-fz** until Bridge repo integrated; table shape documented in REPO-MAPPING |
| 5 `zero_blocks` APIs | **Shim** matching expected surface (auth, tenant, logging) |
| 6 Open items §21 | `bidboard_shared` **deferred** (feature flag / empty migration stub); Origin **fake**; SES **mailhog** later |
| 7 First PR docs only | **BB-001**: docs + directory tree skeleton; application code starts **BB-002** |

Platform gaps from spec (for later BB-001/BB-003 notes): `zero-ci run_tests: false`, commented deploy steps, OTLP unset, weak health checks — **not applicable** until CI wired; bootstrap CI will enable tests explicitly in BB-003.

## Plan for BB-001 (this assignment)

**Branch:** `ticket/BB-001` off `main`.

**Scope (adapted):** Spec says docs only; kickoff adds §17.2 directory tree without application logic.

| Deliverable | Purpose |
|---|---|
| `docs/bidboard/00-repo-inspection.md` | §17.1 checklist with bootstrap answers |
| `docs/bidboard/REPO-MAPPING.md` | Spec §17.2 path → repo path; shim vs real; convention assumptions |
| Directory tree §17.2 | Empty scaffold: `services/bidding/app/...`, `apps/bidboard-ui/src/...`, `infra/bidding/...`, `docs/bidboard/`, placeholders (`.gitkeep`, README stubs where useful) |
| Tests for BB-001 | Structural: tree matches REPO-MAPPING; optional `pytest` collecting zero tests or metadata test only |

**Explicitly out of scope for BB-001:** FastAPI app, migrations, Compose, CI workflows (BB-002, BB-003).

**Acceptance mapping (spec BB-001):**

- Document lists each §17.1 item with path/decision — **00-repo-inspection.md**
- REPO-MAPPING records tree and conventions — **REPO-MAPPING.md**
- Open questions for Dave/platform eng — both docs § Open questions
- No application code — **only tree placeholders and docs**

**Next ticket after BB-001:** BB-002 bidding service scaffold (`uv`, FastAPI, health, JWT tenant logging per FR-ADM-022).

## Open questions (parent / owner)

1. When to clone real `project-bridge` / `zero_blocks` from CodeArtifact vs keep shims?
2. `bidboard_shared` sign-off (§21.3) — remain deferred through Phase 0?
3. Origin internal REST vs MCP wrapper — bootstrap uses mock only until decision §21.2.3.
4. Monorepo vs split frontend repo — bootstrap uses monorepo per §17.2.

## Artifacts on `main` already

- `.cursor/rules/bidboard*.mdc` (§17.8), commit before other code
- `docs/bidboard/Zero-Bid-Board-Build-Spec.md` (copy of upload)