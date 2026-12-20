import type { PersonaConfig, PersonaId } from "./types";

export const PERSONAS: Record<PersonaId, PersonaConfig> = {
  general_contractor: {
    id: "general_contractor",
    labels: {
      myBidsTitle: "My Bids",
      bidVerb: "Bid",
      triageTitle: "Triage",
    },
    defaultHome: "/board/my-bids",
    nav: [
      { path: "/today", label: "Today" },
      { path: "/board/my-bids", label: "My Bids" },
      { path: "/board/calendar", label: "Calendar" },
      { path: "/settings/profile", label: "Settings" },
    ],
  },
  subcontractor: {
    id: "subcontractor",
    labels: {
      myBidsTitle: "My Bids",
      bidVerb: "Bid",
      triageTitle: "Triage",
    },
    defaultHome: "/board/my-bids",
    nav: [
      { path: "/today", label: "Today" },
      { path: "/board/triage", label: "Triage" },
      { path: "/board/my-bids", label: "My Bids" },
      { path: "/settings/profile", label: "Settings" },
    ],
  },
  supplier: {
    id: "supplier",
    labels: {
      myBidsTitle: "Quote Fan-out",
      bidVerb: "Quote",
      triageTitle: "RFQ Inbox",
    },
    defaultHome: "/board/quote-fanout",
    nav: [
      { path: "/today", label: "Today" },
      { path: "/board/quote-fanout", label: "Quote Fan-out" },
      { path: "/quotes", label: "Quotes" },
      { path: "/settings/profile", label: "Settings" },
    ],
  },
  owners_rep: {
    id: "owners_rep",
    labels: {
      myBidsTitle: "Procurements",
      bidVerb: "Procure",
      triageTitle: "Bid Events",
    },
    defaultHome: "/board/procurements",
    nav: [
      { path: "/today", label: "Today" },
      { path: "/board/procurements", label: "Procurements" },
      { path: "/solicitations", label: "Solicitations" },
      { path: "/settings/profile", label: "Settings" },
    ],
  },
};

export const PERSONA_IDS = Object.keys(PERSONAS) as PersonaId[];

export function getPersona(id: PersonaId): PersonaConfig {
  return PERSONAS[id];
}