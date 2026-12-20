import { describe, expect, it } from "vitest";

import { getPersona } from "./config";

describe("persona labels", () => {
  it("supplier uses Quote Fan-out title", () => {
    expect(getPersona("supplier").labels.myBidsTitle).toBe("Quote Fan-out");
  });

  it("subcontractor uses My Bids title", () => {
    expect(getPersona("subcontractor").labels.myBidsTitle).toBe("My Bids");
  });
});