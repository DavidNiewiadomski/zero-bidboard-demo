export type PersonaId =
  | "general_contractor"
  | "subcontractor"
  | "supplier"
  | "owners_rep";

export type PersonaLabels = {
  myBidsTitle: string;
  bidVerb: string;
  triageTitle: string;
};

export type PersonaConfig = {
  id: PersonaId;
  labels: PersonaLabels;
  defaultHome: string;
  nav: { path: string; label: string }[];
};