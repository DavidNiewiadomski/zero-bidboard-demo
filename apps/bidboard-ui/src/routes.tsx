import { Navigate, Route, Routes } from "react-router-dom";
import type { ReactElement } from "react";

import { ModuleLayout } from "./layout/ModuleLayout";
import { PersonaProvider, usePersona } from "./personas/PersonaContext";
import {
  BoardRedirectPage,
  CalendarPage,
  GenericBoardTab,
  GuestPortalPage,
  SettingsSectionPage,
  TodayPage,
  TriagePage,
} from "./pages/routePages";
import { MyBidsPage } from "./pages/MyBidsPage";
import { OpportunityWorkspacePage } from "./pages/OpportunityWorkspacePage";
import { PreviewDevPage } from "./pages/PreviewDevPage";

function PersonaHomeRedirect(): ReactElement {
  const { persona } = usePersona();
  return <Navigate to={persona.defaultHome} replace />;
}

export function AppRoutes(): ReactElement {
  return (
    <PersonaProvider>
      <Routes>
        <Route path="/g/:token" element={<GuestPortalPage />} />
        <Route path="/g/:token/claim" element={<GuestPortalPage />} />
        <Route element={<ModuleLayout />}>
          <Route index element={<PersonaHomeRedirect />} />
          <Route path="today" element={<TodayPage />} />
          <Route path="board" element={<BoardRedirectPage />} />
          <Route path="board/my-bids" element={<MyBidsPage />} />
          <Route path="board/triage" element={<TriagePage />} />
          <Route path="board/team" element={<GenericBoardTab title="Team board" />} />
          <Route path="board/calendar" element={<CalendarPage />} />
          <Route path="board/capacity" element={<GenericBoardTab title="Capacity" />} />
          <Route path="board/review" element={<GenericBoardTab title="Review queue" />} />
          <Route path="board/submitted" element={<GenericBoardTab title="Submitted" />} />
          <Route path="board/archive" element={<GenericBoardTab title="Archive" />} />
          <Route path="board/insights" element={<GenericBoardTab title="Insights" />} />
          <Route path="board/buyout" element={<GenericBoardTab title="Buyout" />} />
          <Route path="board/plan-room" element={<GenericBoardTab title="Plan room" />} />
          <Route path="board/spec-pursuit" element={<GenericBoardTab title="Spec pursuit" />} />
          <Route path="board/quote-fanout" element={<GenericBoardTab title="Quote fan-out" />} />
          <Route path="board/procurements" element={<GenericBoardTab title="Procurements" />} />
          <Route path="board/bid-day" element={<GenericBoardTab title="Bid day" />} />
          <Route path="opportunities/:oppId" element={<OpportunityWorkspacePage />} />
          <Route path="opportunities/:oppId/:tab" element={<OpportunityWorkspacePage />} />
          <Route path="solicitations" element={<GenericBoardTab title="Solicitations" />} />
          <Route path="solicitations/new" element={<GenericBoardTab title="New solicitation" />} />
          <Route path="quotes" element={<GenericBoardTab title="Quotes hub" />} />
          <Route path="inbox" element={<GenericBoardTab title="Intake inbox" />} />
          <Route path="notifications" element={<GenericBoardTab title="Notifications" />} />
          <Route path="onboarding" element={<GenericBoardTab title="Onboarding" />} />
          <Route path="settings/profile" element={<SettingsSectionPage section="profile" />} />
          <Route path="settings/personas" element={<SettingsSectionPage section="personas" />} />
          <Route path="settings/*" element={<SettingsSectionPage section="…" />} />
          <Route path="dev/preview" element={<PreviewDevPage />} />
        </Route>
      </Routes>
    </PersonaProvider>
  );
}