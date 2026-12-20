import { useCallback, useEffect, useState, type ReactElement } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, getDevToken, getTenantId, type ApiError } from "@zero/ui-shim";

type Opp = {
  id: string;
  name: string;
  stage: string;
  row_version: number;
};

type GateCheck = {
  to_stage: string;
  pass: boolean;
  blockers: { type: string; mode: string; message: string }[];
};

const NEXT_STAGES: Record<string, string> = {
  inbox: "reviewing",
  kickoff: "estimating",
  reviewing: "go_no_go",
};

export function OpportunityWorkspacePage(): ReactElement {
  const { oppId } = useParams<{ oppId: string }>();
  const [opp, setOpp] = useState<Opp | null>(null);
  const [gates, setGates] = useState<GateCheck[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [note, setNote] = useState("");

  const auth = () => ({ token: getDevToken(), tenantId: getTenantId() });

  const load = useCallback(async () => {
    if (!oppId) {
      return;
    }
    const { token, tenantId } = auth();
    if (!token || !tenantId) {
      return;
    }
    const row = await apiFetch<Opp>(`/api/bidding/v1/opportunities/${oppId}`, { token, tenantId });
    setOpp(row);
    const g = await apiFetch<{ data: GateCheck[] }>(
      `/api/bidding/v1/opportunities/${oppId}/gates`,
      { token, tenantId },
    );
    setGates(g.data);
  }, [oppId]);

  useEffect(() => {
    void load().catch((e: ApiError) => {
      setMessage(e.detail ?? "Not found");
    });
  }, [load]);

  const transition = async (toStage: string): Promise<void> => {
    if (!opp || !oppId) {
      return;
    }
    const { token, tenantId } = auth();
    if (!token || !tenantId) {
      return;
    }
    setMessage(null);
    try {
      const updated = await apiFetch<Opp>(`/api/bidding/v1/opportunities/${oppId}/transition`, {
        method: "POST",
        token,
        tenantId,
        body: JSON.stringify({
          to_stage: toStage,
          expected_stage: opp.stage,
          note: note || undefined,
        }),
      });
      setOpp(updated);
      setMessage(`Moved to ${updated.stage}`);
      await load();
    } catch (e) {
      const err = e as ApiError;
      const body = err.body as {
        gates?: { type: string; message: string }[];
        detail?: string;
      } | undefined;
      if (body?.gates?.length) {
        setMessage(body.gates.map((g) => `${g.type}: ${g.message}`).join(" · "));
      } else {
        setMessage(err.detail ?? "Transition blocked");
      }
    }
  };

  if (!oppId) {
    return <p>Missing opportunity</p>;
  }

  const suggested = opp ? NEXT_STAGES[opp.stage] : undefined;

  return (
    <div>
      <p>
        <Link to="/board/my-bids">← Back to list</Link>
      </p>
      {opp ? (
        <>
          <h2>{opp.name}</h2>
          <p>
            <strong>Stage:</strong> {opp.stage}
          </p>
        </>
      ) : (
        <p>Loading…</p>
      )}
      <section className="card">
        <h3>Gates (next steps)</h3>
        <ul>
          {gates.map((g) => (
            <li key={g.to_stage}>
              {g.to_stage}: {g.pass ? "✓ clear" : `blocked (${g.blockers.map((b) => b.type).join(", ")})`}
            </li>
          ))}
        </ul>
      </section>
      {suggested && opp ? (
        <section className="card">
          <h3>Advance stage</h3>
          <label htmlFor="note">Note (optional)</label>
          <input id="note" type="text" value={note} onChange={(e) => setNote(e.target.value)} />
          <div className="row">
            <button type="button" onClick={() => void transition(suggested)}>
              Move to {suggested}
            </button>
          </div>
          {message ? <p className="subtitle">{message}</p> : null}
        </section>
      ) : null}
    </div>
  );
}