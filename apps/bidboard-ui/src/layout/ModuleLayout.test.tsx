import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { setDevToken, setTenantId } from "@zero/ui-shim";

import { PersonaProvider } from "../personas/PersonaContext";
import { ModuleLayout } from "./ModuleLayout";

function shell() {
  return render(
    <MemoryRouter initialEntries={["/board/my-bids"]}>
      <PersonaProvider>
        <Routes>
          <Route element={<ModuleLayout />}>
            <Route path="board/my-bids" element={<div>page</div>} />
          </Route>
        </Routes>
      </PersonaProvider>
    </MemoryRouter>,
  );
}

describe("ModuleLayout persona switch", () => {
  it("updates headline label when persona changes", () => {
    setDevToken("test-token");
    setTenantId("00000000-0000-4000-8000-000000000010");
    shell();
    expect(screen.getByTestId("persona-my-bids-title")).toHaveTextContent("My Bids");
    fireEvent.change(screen.getByLabelText("Active persona"), {
      target: { value: "supplier" },
    });
    expect(screen.getByTestId("persona-my-bids-title")).toHaveTextContent("Quote Fan-out");
  });
});