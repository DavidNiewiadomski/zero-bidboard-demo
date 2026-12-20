import type { PersonaId } from "../personas/types";

export type DemoPreset = {
  id: "delta_sub" | "keystone_gc";
  label: string;
  personaId: PersonaId;
};

export const DEMO_PRESETS: DemoPreset[] = [
  { id: "delta_sub", label: "Delta Mechanical (subcontractor)", personaId: "subcontractor" },
  { id: "keystone_gc", label: "Keystone Builders (GC)", personaId: "general_contractor" },
];