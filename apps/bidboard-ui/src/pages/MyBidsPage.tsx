import { useCallback, useEffect, useState, type ReactElement } from "react";
import { Link } from "react-router-dom";
import { apiFetch, getDevToken, getTenantId, type ApiError } from "@zero/ui-shim";

import { usePersona } from "../personas/PersonaContext";

type OppRow = {
  id: string;
  name: string;
  stage: string;
  due_at: string | null;
};

export function MyBidsPage(): ReactElement {
  const { persona } = usePersona();
  const [rows, setRows] = useState<OppRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    const token = getDevToken();
    const tenantId = getTenantId();
    if (!token || !tenantId) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<{ data: OppRow[] }>("/api/bidding/v1/opportunities", {
        token,
        tenantId,
      });
      setRows(res.data);
    } catch (e) {
      const err = e as ApiError;
      setError(typeof err.detail === "string" ? err.detail : "Could not load opportunities");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div>
      <h2>{persona.labels.myBidsTitle}</h2>
      <p className="subtitle">
        Open a job to review stage, run gates, and move the pipeline forward.
      </p>
      {loading ? <p>Loading…</p> : null}
      {error ? <p className="pill bad">{error}</p> : null}
      {!loading && rows.length === 0 ? <p>No opportunities yet — run <code>make seed</code>.</p> : null}
      <table className="opp-table" aria-label={persona.labels.myBidsTitle}>
        <thead>
          <tr>
            <th scope="col">Name</th>
            <th scope="col">Stage</th>
            <th scope="col">Due</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id}>
              <td>
                <Link to={`/opportunities/${r.id}`}>{r.name}</Link>
              </td>
              <td>{r.stage}</td>
              <td>{r.due_at ? new Date(r.due_at).toLocaleDateString() : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}