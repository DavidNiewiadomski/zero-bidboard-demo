# FZ Bid Board — UI component map (BB-014 bootstrap)

Module mount: `/fz-bidboard` (`apps/bidboard-ui`). Shell: `ModuleLayout` + persona-driven nav from `src/personas/config.ts`.

| Route (spec §6.2) | Page component | Ticket |
|-------------------|----------------|--------|
| `/today` | `TodayPage` | BB-042 |
| `/board/my-bids` | `MyBidsPage` | BB-019 |
| `/board/triage` | `TriagePage` | BB-027 |
| `/board/calendar` | `CalendarPage` | BB-021 |
| `/opportunities/:oppId` | `OpportunityWorkspacePage` | BB-022 |
| `/settings/*` | `SettingsSectionPage` | BB-011b |
| `/dev/preview` | `PreviewDevPage` | PREVIEW crit |

Shared: `EmptyState` (placeholder until feature tickets land). API: `src/api/client.ts` + generated `openapi.d.ts` (`npm run generate:api`).