// Base URL of the FastAPI backend. Override per-environment with VITE_API_URL.
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export function getToken(): string | null {
  return localStorage.getItem("access_token");
}

function buildHeaders(options: RequestInit): Headers {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

// Exchange the stored refresh token for a fresh access token. Returns true on success.
async function tryRefresh(): Promise<boolean> {
  const refresh = localStorage.getItem("refresh_token");
  if (!refresh) return false;

  const resp = await fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refresh }),
  });
  if (!resp.ok) return false;

  const data = await resp.json();
  localStorage.setItem("access_token", data.access_token);
  localStorage.setItem("refresh_token", data.refresh_token);
  return true;
}

// Fetch wrapper: prefixes the API URL, attaches the bearer token, and on a 401
// (expired access token) refreshes once and retries before giving up.
export async function apiFetch(path: string, options: RequestInit = {}): Promise<Response> {
  let resp = await fetch(`${API_URL}${path}`, { ...options, headers: buildHeaders(options) });

  if (resp.status === 401) {
    if (await tryRefresh()) {
      resp = await fetch(`${API_URL}${path}`, { ...options, headers: buildHeaders(options) });
    } else {
      // Refresh token is gone/invalid too -> the session is dead.
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      window.location.href = "/login";
    }
  }
  return resp;
}
