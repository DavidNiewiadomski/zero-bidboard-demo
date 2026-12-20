# Zero Bid Board — localhost troubleshooting

Preview URL (only valid entry point):

**http://localhost:5173/fz-bidboard/**

Use **your Mac**, with **Postgres**, **Redis**, and **`make dev`** running in the unpacked repo. See [PREVIEW.md](./PREVIEW.md).

## Symptom → cause → fix

### Connection refused (`localhost` won’t connect)

| Check | Fix |
|--------|-----|
| Nothing listening on 5173 / 8000 | In the repo: `make demo` then `make dev` (or `bash scripts/dev.sh up`). Wait until the script prints `Preview ready`. |
| Terminal closed after `make dev` | Servers run in **tmux**; closing the window does not stop them. If you killed the shell without tmux, run `make dev` again. |
| Wrong machine | Servers must run **on the same Mac** as the browser — not on a remote VM or cloud agent. |

Verify:

```bash
curl -s http://127.0.0.1:8000/health/live   # {"status":"ok"}
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:5173/fz-bidboard/   # 200
```

### Blank page or “Cannot GET /fz-bidboard”

| Cause | Fix |
|--------|-----|
| **Missing trailing slash** | Open **http://localhost:5173/fz-bidboard/** (note the `/` at the end). Recent builds redirect `/fz-bidboard` → `/fz-bidboard/` in dev; restart `make dev` after updating. |
| **Wrong path** | `http://localhost:5173/` alone only redirects to `/fz-bidboard/`. Do not use a cloud or Try Live URL. |
| **JavaScript error** | Chrome/Safari DevTools → Console. Re-run `cd apps/bidboard-ui && npm install` and `make dev`. |

### Demo login fails / empty opportunity list

| Cause | Fix |
|--------|-----|
| Demo seed not loaded | `make seed` or `make demo` (includes seed), then restart API: `make dev`. |
| API not running or **stale API** on :8000 | `make dev` now stops old processes on 8000/5173 before restart. If demo login returns 404, kill old uvicorn and run `make dev` again. |
| Postgres empty / wrong DB | `export DATABASE_URL=postgresql://bidding:bidding@localhost:5432/bidding`; run `make demo`. |

Test demo login:

```bash
curl -s -X POST http://127.0.0.1:8000/api/bidding/v1/demo/login \
  -H 'Content-Type: application/json' \
  -d '{"preset":"delta_sub"}' | head -c 80
# Expect JSON with "token" (not 404)
```

### API `403` / `module_disabled`

Bid Board is off for that tenant in `org_settings.feature_flags.bidboard`.

| Fix |
|-----|
| Run `make demo` or `scripts/preview_dev_setup.py` + `make seed`. |
| Demo login uses Delta / Keystone tenants that are seeded with `bidboard_enabled=true`. |
| Do not paste the old preview-only tenant id unless you enabled the module for it. |

### API `401` / `health/ready` 503

| Issue | Fix |
|--------|-----|
| 401 | Use **Demo login** on the UI, or mint JWT with matching `JWT_SECRET` / `JWT_AUDIENCE` (see PREVIEW.md). |
| 503 ready | Start **Redis**: `brew services start redis`. Check `DATABASE_URL` and Postgres. |

### `make dev` says address already in use

Another uvicorn or Vite is still running. From repo root:

```bash
bash scripts/dev.sh up
```

Current `dev.sh` frees ports **8000** and **5173** before starting (requires `lsof` on macOS).

### Opened localhost without cloning the repo

You must have the project on disk (tarball unpack or `git clone`). There is no hosted preview for this demo — only **localhost** after setup per [PREVIEW.md](./PREVIEW.md).

## Still stuck?

Capture and share:

1. Output of `curl` commands above  
2. `tmux capture-pane -t bidboard-preview-api -p | tail -30` (if using tmux)  
3. Browser console errors on **http://localhost:5173/fz-bidboard/**