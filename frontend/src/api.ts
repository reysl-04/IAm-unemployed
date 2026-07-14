// Base URL of the FastAPI backend. Override per-environment with VITE_API_URL.
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

// The access token lives in memory only (never localStorage), so an injected
// script can't read it. The refresh token is an httpOnly cookie the browser
// attaches automatically to /auth/* requests and that JS cannot read.
let accessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

function buildHeaders(options: RequestInit): Headers {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  return headers;
}

// Exchange the httpOnly refresh cookie for a fresh access token. Returns true on
// success. Uses raw fetch (not apiFetch) so it can't recurse on a 401.
export async function tryRefresh(): Promise<boolean> {
  const resp = await fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!resp.ok) {
    accessToken = null;
    return false;
  }
  const data = await resp.json();
  accessToken = data.access_token;
  return true;
}

// Fetch wrapper: attaches the in-memory bearer token, sends cookies, and on a
// 401 (expired access token) refreshes once and retries before giving up.
export async function apiFetch(path: string, options: RequestInit = {}): Promise<Response> {
  let resp = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: buildHeaders(options),
    credentials: "include",
  });

  if (resp.status === 401) {
    if (await tryRefresh()) {
      resp = await fetch(`${API_URL}${path}`, {
        ...options,
        headers: buildHeaders(options),
        credentials: "include",
      });
    } else {
      accessToken = null;
      window.location.href = "/login";
    }
  }
  return resp;
}
