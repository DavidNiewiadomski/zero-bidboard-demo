# Deferred scope (intentional)

User scope as of 2026-12-20: **localhost demo for iteration**, not full §20 ship or prod DevOps.

## Skipped until product iteration resumes

| Area | Tickets / work | Reason |
|------|----------------|--------|
| AWS / CDK / Copilot deploy | **BB-013** and later infra deploy tickets | No cloud deploy for demo |
| Merge queue, pip-audit, promotion gates | CI hardening beyond `make dev` | Local preview only |
| Full observability stack | **BB-016**, CloudWatch dashboards, X-Ray alarms | Not needed for localhost |
| Environment promotion | staging/prod pipelines | Deferred |
| Full §20 ticket sweep | Remaining ~80+ tickets | Resume after demo feedback |

## Still in scope for **ready_for_demo**

- `preview/main`, `make dev`, `make seed`, **PREVIEW.md** + 5-minute script
- Opportunities CRUD, transitions/gates, module flag, UI shell polish
- Functional UI for list → detail → transition walkthrough
- Demo-critical pytest + export handoff script