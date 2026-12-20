import { useCallback, useEffect, useMemo, useState, type ReactElement } from "react";
import {
  apiFetch,
  getDevToken,
  getTenantId,
  setDevToken,
  setTenantId,
  type ApiError,
} from "@zero/ui-shim";

const DEFAULT_TENANT = "00000000-0000-4000-8000-000000000001";

export function PreviewDevPage(): ReactElement {
  const [tokenInput, setTokenInput] = useState(() => getDevToken() ?? "");
  const [tenantInput, setTenantInput] = useState(() => getTenantId() ?? DEFAULT_TENANT);
  const [log, setLog] = useState<string>("");
  const [, setLastOppId] = useState("");
  const [busy, setBusy] = useState(false);

  const token = useMemo(() => getDevToken(), [tokenInput]);
  const tenantId = useMemo(() => getTenantId() ?? DEFAULT_TENANT, [tenantInput]);

  const appendLog = useCallback((title: string, data: unknown) => {
    setLog(`${title}\n${JSON.stringify(data, null, 2)}\n\n`);
  }, []);

  const saveAuth = (): void => {
    setDevToken(tokenInput);
    setTenantId(tenantInput);
    appendLog("Saved auth", { tenantId: tenantInput });
  };

  const run = async (title: string, fn: () => Promise<unknown>): Promise<void> => {
    setBusy(true);
    try {
      const result = await fn();
      appendLog(title, result);
    } catch (err) {
      const apiErr = err as ApiError;
      appendLog(`${title} (error)`, apiErr.body ?? String(err));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const live = await apiFetch<{ status: string }>("/health/live");
        if (!cancelled) {
          appendLog("Boot health/live", live);
        }
      } catch (err) {
        if (!cancelled) {
          appendLog("Boot health/live (error)", String(err));
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [appendLog]);

  return (
    <div className="layout">
      <header>
        <h2>Local API preview</h2>
        <p className="subtitle">JWT + smoke actions for critique (PREVIEW.md).</p>
      </header>

      <section className="card">
        <h3>Dev authentication</h3>
        <label htmlFor="tenant">Tenant ID (X-Tenant-ID)</label>
        <input
          id="tenant"
          type="text"
          value={tenantInput}
          onChange={(e) => setTenantInput(e.target.value)}
        />
        <label htmlFor="token">Bearer token</label>
        <textarea
          id="token"
          rows={4}
          value={tokenInput}
          onChange={(e) => setTokenInput(e.target.value)}
          placeholder="eyJ..."
        />
        <div className="row">
          <button type="button" onClick={saveAuth}>
            Save to browser
          </button>
          <span className={token ? "pill ok" : "pill bad"}>
            {token ? "Token set" : "No token"}
          </span>
        </div>
      </section>

      <section className="card">
        <h3>Opportunities</h3>
        <div className="row">
          <button
            type="button"
            disabled={busy || !token}
            onClick={() =>
              void run("opportunities list", () =>
                apiFetch("/api/bidding/v1/opportunities", { token, tenantId }),
              )
            }
          >
            List opportunities
          </button>
          <button
            type="button"
            disabled={busy || !token}
            onClick={() =>
              void run("opportunity create", async () => {
                const created = await apiFetch<{ id: string }>(
                  "/api/bidding/v1/opportunities",
                  {
                    method: "POST",
                    token,
                    tenantId,
                    headers: { "Idempotency-Key": `ui-opp-${Date.now()}` },
                    body: JSON.stringify({
                      name: `Preview bid ${new Date().toLocaleTimeString()}`,
                      direction: "bid_out",
                      persona: "general_contractor",
                      source_channel: "manual",
                    }),
                  },
                );
                setLastOppId(created.id);
                return created;
              })
            }
          >
            Create opportunity
          </button>
        </div>
      </section>

      <section className="card">
        <h3>Last response</h3>
        <pre>{log || "Run an action above."}</pre>
      </section>
    </div>
  );
}