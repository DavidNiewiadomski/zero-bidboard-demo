import { render } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { axe } from "vitest-axe";

import { PersonaProvider } from "../personas/PersonaContext";
import { ModuleLayout } from "./ModuleLayout";

describe("ModuleLayout a11y", () => {
  it("has no axe violations on shell", async () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/board/my-bids"]}>
        <PersonaProvider>
          <Routes>
            <Route element={<ModuleLayout />}>
              <Route path="board/my-bids" element={<div>My bids</div>} />
            </Route>
          </Routes>
        </PersonaProvider>
      </MemoryRouter>,
    );
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });
});