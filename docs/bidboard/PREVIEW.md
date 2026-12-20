# Zero Bid Board — preview on your Mac (David)

The product demo runs **only in your browser on your laptop** at:

**http://localhost:5173/fz-bidboard**

No cloud preview URL, no remote VM, and no “Try Live” substitute counts as the demo.

## Non-coder (David) — three steps

1. **Get the project folder** on your Mac (pick one):
   - **GitHub (after team pushes code):**  
     `git clone https://github.com/DavidNiewiadomski/zero-bidboard-preview.git`  
     `cd zero-bidboard-preview && git checkout preview/main`  
     (Until `preview/main` is pushed, the repo may only contain a README — use the zip/tarball below.)
   - **Zip / tarball (if GitHub not ready):** copy **`zero-bidboard-preview.tar.gz`** (or a zip of the repo) via AirDrop, USB, or shared drive. Unzip or `tar -xzf …` so you have a folder with `Start-Bid-Board-Demo.command` in it.
2. **Double-click** **`Start-Bid-Board-Demo.command`** in that folder (first run installs Homebrew packages and may take several minutes).
3. **Browser** opens automatically — use only **http://localhost:5173/fz-bidboard** (pick **Delta Mechanical** or **Keystone**). **Leave the Terminal window open** while reviewing.

If double-click does nothing: open **Terminal**, drag the project folder in, then run:

```bash
bash scripts/mac-first-run.sh
```

More help: [TROUBLESHOOTING.md](./TROUBLESHOOTING.md).

## How you get the code (manual / engineer path)

**Git clone:** `https://github.com/DavidNiewiadomski/zero-bidboard-preview` — branch **`preview/main`**.

Or use the source tarball (**`zero-bidboard-preview.tar.gz`**, built by `scripts/export-source-tarball.sh`).

### 1. Copy the tarball to your Mac

Pick one:

| Method | Steps |
|--------|--------|
| **AirDrop / USB** | Save `zero-bidboard-preview.tar.gz` to `~/Downloads`. |
| **scp from a shared machine** | `scp user@host:/path/to/zero-bidboard-preview.tar.gz ~/Downloads/` |
| **Self-hosted worker (later)** | Same layout: download or sync the folder, then follow unpack below. |

### 2. Unpack and one-time setup

```bash
cd ~
mkdir -p zero-bidboard-preview
tar -xzf ~/Downloads/zero-bidboard-preview.tar.gz -C zero-bidboard-preview
cd zero-bidboard-preview
```

Prerequisites on macOS:

| Tool | Install hint |
|------|----------------|
| **Homebrew** | https://brew.sh |
| **Postgres 16** | `brew install postgresql@16` then start: `brew services start postgresql@16` |
| **Redis 7** | `brew install redis` then `brew services start redis` |
| **Python 3.12+** | `brew install python@3.12` |
| **uv** | `curl -LsSf https://astral.sh/uv/install.sh | sh` |
| **Node.js 22+** | `brew install node@22` |

Create the bidding database (once):

```bash
createuser -s bidding 2>/dev/null || true
createdb -O bidding bidding 2>/dev/null || true
psql -d postgres -c "ALTER USER bidding WITH PASSWORD 'bidding';" 2>/dev/null || true
```

API environment (once per machine, or use `services/bidding/.env`):

```bash
export ENVIRONMENT=local
export JWT_SECRET=local-dev-only-change-me
export JWT_AUDIENCE=bidding-local
export DATABASE_URL=postgresql://bidding:bidding@localhost:5432/bidding
export REDIS_URL=redis://localhost:6379/0
```

Install dependencies:

```bash
cd services/bidding && ~/.local/bin/uv sync --all-extras
cd ../../apps/bidboard-ui && npm install
cd ../..
```

### 3. Database + demo seed

```bash
make demo
```

This runs migrations and seeds **Delta Mechanical** (subcontractor) and **Keystone Builders** (GC), plus ISO test fixtures.

### 4. Start the stack

```bash
make dev
```

Opens API on **:8000** and Vite on **:5173** (tmux sessions `bidboard-preview-api` / `bidboard-preview-ui`).

Open **Chrome or Safari**:

**http://localhost:5173/fz-bidboard**

### 5. Demo login (no manual JWT)

On the welcome screen, choose:

- **Delta Mechanical (subcontractor)** — ~40 seeded opportunities  
- **Keystone Builders (GC)** — ~20 seeded opportunities  

Tokens are minted by the API in `local` only (`POST /api/bidding/v1/demo/login`).

### Optional: manual JWT

```bash
cd services/bidding
uv run python scripts/mint_dev_jwt.py \
  --tenant-id 00000000-0000-4000-8000-0000000000010 \
  --user-id 00000000-0000-4000-8000-000000000011 \
  --role admin
```

Paste token + tenant id on **/fz-bidboard/dev/preview** (engineer smoke only).

## What to walk through

See **[DEMO-WALKTHROUGH.md](./DEMO-WALKTHROUGH.md)** for a 5–10 minute customer script (list → detail → gates → transition).

## Regenerate tarball (for the team)

From repo root:

```bash
bash scripts/export-source-tarball.sh
# produces ./zero-bidboard-preview.tar.gz
```

## Troubleshooting

See **[TROUBLESHOOTING.md](./TROUBLESHOOTING.md)** (blank page, connection refused, demo login 404, `module_disabled`).

## Deferred work

Production deploy, CDK, and full §20 ship items are listed in **[BACKLOG.md](./BACKLOG.md)** — not required for this preview.