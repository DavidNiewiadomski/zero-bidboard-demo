import { NavLink, Outlet } from "react-router-dom";
import type { ReactElement } from "react";
import { getDevToken, getTenantId } from "@zero/ui-shim";

import { DemoLoginBar } from "../components/DemoLoginBar";
import { usePersona } from "../personas/PersonaContext";
import { PERSONA_IDS, getPersona } from "../personas/config";
import type { PersonaId } from "../personas/types";

export function ModuleLayout(): ReactElement {
  const { persona, personaId, setPersonaId } = usePersona();
  if (!getDevToken() || !getTenantId()) {
    return (
      <div className="layout">
        <DemoLoginBar />
      </div>
    );
  }
  return (
    <div className="module-shell">
      <header className="module-header">
        <PersonaTitle />
        <label className="persona-switch">
          Persona
          <select
            aria-label="Active persona"
            value={personaId}
            onChange={(e) => setPersonaId(e.target.value as PersonaId)}
          >
            {PERSONA_IDS.map((id) => (
              <option key={id} value={id}>
                {getPersona(id).labels.bidVerb} · {id.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
      </header>
      <nav className="module-nav" aria-label="Bid Board">
        {persona.nav.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
          >
            {item.label}
          </NavLink>
        ))}
        <NavLink to="/dev/preview" className="nav-link nav-dev">
          Dev preview
        </NavLink>
      </nav>
      <main className="module-main">
        <Outlet />
      </main>
    </div>
  );
}

function PersonaTitle(): ReactElement {
  const { persona } = usePersona();
  return (
    <h1 data-testid="persona-my-bids-title">{persona.labels.myBidsTitle}</h1>
  );
}