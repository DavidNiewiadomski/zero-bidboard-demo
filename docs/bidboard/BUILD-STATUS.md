# Zero Bid Board — build status (heartbeat)

Mirror of the Library heartbeat at `/cursor/stores/self/docs/bidboard/BUILD-STATUS.md`.

| Field | Value |
|-------|--------|
| **status** | `ready_for_demo` |
| **last_updated** | 2026-12-20T01:15:00Z |
| **preview_branch** | `preview/main` |
| **pytest_count** | 76 |
| **tickets_completed** | BB-001–011, BB-004, BB-012, BB-014, BB-017, BB-018, BB-015 (demo seed + customer UI) |
| **current_ticket** | — (critique loop) |
| **next_up** | User feedback on localhost demo; then prioritized §20 tickets in BACKLOG.md |
| **preview** | David's Mac only — [PREVIEW.md](./PREVIEW.md), [DEMO-WALKTHROUGH.md](./DEMO-WALKTHROUGH.md) |

When **status** is `ready_for_demo`, unpack per PREVIEW.md → `make demo` → `make dev` → **http://localhost:5173/fz-bidboard**.