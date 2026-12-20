const TOKEN_KEY = "zero.bidboard.devToken";
const TENANT_KEY = "zero.bidboard.tenantId";

export function getDevToken(): string | null {
  if (typeof localStorage === "undefined") {
    return null;
  }
  return localStorage.getItem(TOKEN_KEY);
}

export function setDevToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token.trim());
}

export function getTenantId(): string | null {
  if (typeof localStorage === "undefined") {
    return null;
  }
  return localStorage.getItem(TENANT_KEY);
}

export function setTenantId(tenantId: string): void {
  localStorage.setItem(TENANT_KEY, tenantId.trim());
}

export type ApiError = {
  status: number;
  code?: string;
  title?: string;
  detail?: string;
  body: unknown;
};

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { token?: string | null; tenantId?: string | null } = {},
): Promise<T> {
  const { token, tenantId, headers: initHeaders, ...rest } = options;
  const headers = new Headers(initHeaders);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (tenantId) {
    headers.set("X-Tenant-ID", tenantId);
  }
  if (rest.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...rest, headers });
  const contentType = response.headers.get("content-type") ?? "";
  const body: unknown = contentType.includes("application/json")
    ? await response.json()
    : await response.text();
  if (!response.ok) {
    const err = body as Record<string, unknown>;
    const error: ApiError = {
      status: response.status,
      code: typeof err.code === "string" ? err.code : undefined,
      title: typeof err.title === "string" ? err.title : undefined,
      detail: typeof err.detail === "string" ? err.detail : undefined,
      body,
    };
    throw error;
  }
  return body as T;
}