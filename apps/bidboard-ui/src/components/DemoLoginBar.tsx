import { useState, type ReactElement } from "react";
import { apiFetch, setDevToken, setTenantId } from "@zero/ui-shim";

import { DEMO_PRESETS } from "../demo/presets";
import { usePersona } from "../personas/PersonaContext";

type LoginResponse = {
  token: string;
  tenant_id: string;
  label: string;
};

export function DemoLoginBar(): ReactElement {
  const { setPersonaId } = usePersona();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  const signIn = async (preset: (typeof DEMO_PRESETS)[number]): Promise<void> => {
    setBusy(true);
    setMessage(null);
    try {
      const res = await apiFetch<LoginResponse>("/api/bidding/v1/demo/login", {
        method: "POST",
        body: JSON.stringify({ preset: preset.id }),
      });
      setDevToken(res.token);
      setTenantId(res.tenant_id);
      setPersonaId(preset.personaId);
      setMessage(`Signed in as ${res.label}`);
      window.location.assign("/fz-bidboard/board/my-bids");
    } catch (err) {
      setMessage(
        "Demo login failed. Run `make seed` and ensure the API is up on port 8000.",
      );
      console.error(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="card demo-login" aria-label="Demo sign-in">
      <h2>Welcome</h2>
      <p className="subtitle">Choose a demo company to explore Bid Board on your machine.</p>
      <div className="row">
        {DEMO_PRESETS.map((p) => (
          <button
            key={p.id}
            type="button"
            disabled={busy}
            onClick={() => void signIn(p)}
          >
            {p.label}
          </button>
        ))}
      </div>
      {message ? <p className="subtitle">{message}</p> : null}
    </section>
  );
}