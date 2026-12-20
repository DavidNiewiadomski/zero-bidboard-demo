/**
 * Thin API client — types generated from OpenAPI (`npm run generate:api`).
 */
import { apiFetch } from "@zero/ui-shim";

export type OpportunitiesListResponse = {
  data: Array<{
    id: string;
    name: string;
    stage: string;
  }>;
  next_cursor: string | null;
};

export async function listOpportunities(
  auth: { token: string; tenantId: string },
): Promise<OpportunitiesListResponse> {
  return apiFetch<OpportunitiesListResponse>("/api/bidding/v1/opportunities", {
    token: auth.token,
    tenantId: auth.tenantId,
  });
}