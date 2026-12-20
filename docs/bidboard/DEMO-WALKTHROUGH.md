# Zero Bid Board — 5–10 minute demo walkthrough (customer view)

Use **http://localhost:5173/fz-bidboard** in your browser after `make demo` and `make dev`. Follow [PREVIEW.md](./PREVIEW.md) if anything is not running.

## Story

You are a **subcontractor estimator** at Delta Mechanical, reviewing active pursuits, opening a job packet, and trying to advance one bid — hitting a **gate** when documents are missing, then succeeding on another opportunity.

## 1. Sign in (1 min)

1. Open **http://localhost:5173/fz-bidboard**
2. Click **Delta Mechanical (subcontractor)**
3. You land on **My Bids** with a table of seeded opportunities (names, stages, due dates).

**Look for:** Persona nav (Today, Triage, My Bids, Settings). Header shows **My Bids** for this persona.

## 2. Browse the pipeline (2 min)

1. Scroll the list; note mixed **stages** (`kickoff`, `reviewing`, `estimating`, etc.).
2. Optional: use the **Persona** dropdown (header) to switch labels — e.g. **general_contractor** — then return to **subcontractor** and demo login again if needed.

## 3. Gate demo — blocked transition (2 min)

1. Open **Lakeshore County HVAC — gate demo** (seeded in `kickoff` without documents).
2. On the opportunity page, read **Gates (next steps)** — kickoff → estimating should show **blocked** (documents gate).
3. Under **Advance stage**, click **Move to estimating**.
4. Confirm you see a clear **blocker message** (documents required), not a silent failure.

## 4. Successful transition (2 min)

1. Go back to **My Bids**.
2. Open an opportunity in **kickoff** or **inbox** that shows gates **clear** for the next step (or pick one already in `reviewing`).
3. Add an optional note, click **Move to …** for the suggested next stage.
4. Confirm **Stage** updates and gate list refreshes.

## 5. Keystone (GC) — optional (2 min)

1. Sign out by clearing site data for `localhost` or open a private window.
2. Return to **http://localhost:5173/fz-bidboard**
3. Click **Keystone Builders (GC)**.
4. Browse **My Bids** — smaller tenant, GC-oriented seed data.

## 6. Internal smoke (skip in customer demo)

**http://localhost:5173/fz-bidboard/dev/preview** — API health, manual JWT, create opportunity. For engineers only.

## Feedback

Note anything that breaks this script, feels confusing, or mismatches how subs/GCs work in the field. That drives the next iteration on `preview/main`.