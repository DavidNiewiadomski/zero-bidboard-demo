import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactElement,
  type ReactNode,
} from "react";

import { getPersona, PERSONA_IDS } from "./config";
import type { PersonaConfig, PersonaId } from "./types";

const STORAGE_KEY = "bidboard.persona";

type PersonaContextValue = {
  persona: PersonaConfig;
  personaId: PersonaId;
  setPersonaId: (id: PersonaId) => void;
};

const PersonaContext = createContext<PersonaContextValue | null>(null);

function readStoredPersona(): PersonaId {
  if (typeof localStorage === "undefined") {
    return "general_contractor";
  }
  const raw = localStorage.getItem(STORAGE_KEY);
  if (raw && PERSONA_IDS.includes(raw as PersonaId)) {
    return raw as PersonaId;
  }
  return "general_contractor";
}

export function PersonaProvider({ children }: { children: ReactNode }): ReactElement {
  const [personaId, setPersonaIdState] = useState<PersonaId>(readStoredPersona);
  const setPersonaId = useCallback((id: PersonaId) => {
    setPersonaIdState(id);
    localStorage.setItem(STORAGE_KEY, id);
  }, []);
  const persona = useMemo(() => getPersona(personaId), [personaId]);
  const value = useMemo(
    () => ({ persona, personaId, setPersonaId }),
    [persona, personaId, setPersonaId],
  );
  return <PersonaContext.Provider value={value}>{children}</PersonaContext.Provider>;
}

export function usePersona(): PersonaContextValue {
  const ctx = useContext(PersonaContext);
  if (!ctx) {
    throw new Error("usePersona requires PersonaProvider");
  }
  return ctx;
}