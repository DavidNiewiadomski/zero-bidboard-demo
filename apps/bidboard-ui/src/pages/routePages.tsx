import type { ReactElement } from "react";

import { EmptyState } from "../components/EmptyState";
import { usePersona } from "../personas/PersonaContext";

export function TodayPage(): ReactElement {
  return <EmptyState title="Today" description="Persona widgets (BB-042)." />;
}

export function TriagePage(): ReactElement {
  const { persona } = usePersona();
  return <EmptyState title={persona.labels.triageTitle} />;
}

export function CalendarPage(): ReactElement {
  return <EmptyState title="Calendar" description="BB-021." />;
}

export function BoardRedirectPage(): ReactElement {
  const { persona } = usePersona();
  return (
    <EmptyState
      title="Board"
      description={`Default tab: ${persona.defaultHome} (router redirect in production shell).`}
    />
  );
}

export function GenericBoardTab({ title }: { title: string }): ReactElement {
  return <EmptyState title={title} />;
}

export function SettingsSectionPage({ section }: { section: string }): ReactElement {
  return <EmptyState title={`Settings — ${section}`} />;
}

export function GuestPortalPage(): ReactElement {
  return <EmptyState title="Guest portal" description="BB-055; outside Bridge shell." />;
}