# BB-001: Repo inspection (bootstrap)

Ticket: **BB-001** — Repo inspection and mapping.  
Mode: **Greenfield bootstrap** (no Zero RFI Labs GitHub clone on this VM).  
Spec: §17.1 first actions.

## Executive summary

There is no pre-existing `foundation-zero`, `project-bridge`, or `bidding` stub in this workspace. Bootstrap **scaffolds** the monorepo layout from spec §17.2 and documents how local shims stand in for platform libraries and AWS services until integration.

## §17.1 checklist

| # | Action | Finding | Decision | Evidence / path |
|---|---|---|---|---|
| 1 | Inspect Zero RFI Labs repo | Not cloned; no `README`/`CONTRIBUTING`/workflows from platform | **Scaffold new** monorepo at `/agent/zero-bidboard` | This file; `REPO-MAPPING.md` |
| 2 | Match `project-bridge` conventions | No reference repo | **Emulate** §17.2–17.3 (uv, ruff pin, FastAPI layering, Compose mocks) when code lands in BB-002+ | `REPO-MAPPING.md` § Conventions |
| 3 | `bidding` service exists? | No | **Create** `services/bidding/` (skeleton only in BB-001) | `services/bidding/` |
| 4 | Module registry / `list_my_modules` | No Bridge backend | **`mock-fz`** service + documented registry shape; real wiring in BB-004 | `infra/mocks/mock-fz/` (stub dir) |
| 5 | `zero_blocks` APIs | Not on CodeArtifact in bootstrap | **`packages/zero_blocks_shim/`** mirroring auth, tenant, logging surface | `packages/zero_blocks_shim/` |
| 6 | §21 blockers | `bidboard_shared` needs platform sign-off; no Origin REST | **Interfaces + fakes**; shared schema migration **deferred** (revision placeholder only) | `REPO-MAPPING.md` § Deferred |
| 7 | First PR docs-only | Adapted: docs + tree placeholders, no FastAPI | **Done in BB-001** on `ticket/BB-001` | `docs/bidboard/*.md` |

## Platform doc gaps (for BB-003)

| Gap (spec §18.1 / §21.4) | Bootstrap note |
|---|---|
| `zero-ci` `run_tests: false` | N/A until workflows added; BB-003 will set `run_tests: true` |
| Commented deploy steps | Bootstrap has no CD until BB-013 |
| OTLP unset | BB-013 / shim logs to stdout |
| Health checks always 200 | BB-002 implements real `/health/ready` with 503 |

## Related repositories (not present)

| Name | Expected role | Bootstrap substitute |
|---|---|---|
| `project-bridge` | CI, Compose, service skeleton | Spec §17.2 tree |
| `zero-ci` | Reusable workflows | Inline workflows in BB-003 (template §18.2) |
| `zero_blocks` | Shared Python lib | `zero_blocks_shim` |
| Foundation Zero frontend | Module shell `@zero/ui` | `ui-shim`, `types-shim` |
| `bidding` ECS service | Production API | To be implemented BB-002+ |

## Open questions (Dave / platform engineering)

1. **Module registry** — Which service owns `list_my_modules` and `feature_flags.bidboard` in production? (§21.2.2)
2. **`bidboard_shared`** — Sign-off for eight shared tables and RLS departure? (§21.3) Until yes: defer shared migration.
3. **Origin API** — Internal REST vs MCP wrapper; credential model. (§21.2.3)
4. **Inbound email** — SES vs provider for `bids+{org_slug}@...` (§21.2.4)
5. **When to replace shims** with CodeArtifact `zero_blocks` and real Bridge UI packages.

## Acceptance (BB-001)

- [x] Each §17.1 item documented with decision
- [x] Open questions listed
- [x] Companion `REPO-MAPPING.md` with paths
- [x] No application service code (placeholders and layout test only)