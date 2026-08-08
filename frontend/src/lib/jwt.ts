// Minimal, dependency-free JWT payload decoder. We never verify the
// signature client-side (the backend is the source of truth for auth) --
// this is only used to read the "role"/"sub"/"tenant_id" claims so the nav
// can show/hide role-gated links without an extra round trip.
export interface JwtPayload {
  sub?: string;
  tenant_id?: string;
  role?: string;
  exp?: number;
  [key: string]: unknown;
}

export function decodeJwt(token: string): JwtPayload | null {
  try {
    const [, payloadB64] = token.split(".");
    if (!payloadB64) return null;
    const normalized = payloadB64.replace(/-/g, "+").replace(/_/g, "/");
    const padded = normalized.padEnd(
      normalized.length + ((4 - (normalized.length % 4)) % 4),
      "="
    );
    const json = atob(padded);
    return JSON.parse(decodeURIComponent(escape(json)));
  } catch {
    return null;
  }
}

export function isTokenExpired(payload: JwtPayload | null): boolean {
  if (!payload?.exp) return false;
  return Date.now() >= payload.exp * 1000;
}
