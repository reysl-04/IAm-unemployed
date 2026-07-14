# 4. JWT auth: in-memory access token + httpOnly refresh cookie

- **Status:** Accepted
- **Date:** 2026-07

## Context

The app is a single-page frontend talking to a separate API. It needs stateless auth that resists
token theft. Keeping tokens in `localStorage` leaves them readable by any
JavaScript, so a single XSS bug hands an attacker a long-lived session.

## Decision

Split the two tokens by lifetime and exposure:

- **Access token** (short-lived JWT): held **in memory** in the SPA and sent as
  `Authorization: Bearer`. It is never persisted.
- **Refresh token** (long-lived): stored in an **`httpOnly`, `SameSite`, `Secure` (in production)**
  cookie scoped to `/auth`. It is **rotated on every refresh** and validated against a server-side
  hash (`rt_hash`); logout clears the cookie and the hash.

On a 401 (or on app load), the SPA silently calls `POST /auth/refresh`; the cookie rides along and a
new access token comes back.

## Consequences

- **`httpOnly` defends the refresh token against XSS** — JavaScript cannot read it, so an injected
  script cannot exfiltrate it. (`httpOnly` does *not* address CSRF.)
- **`SameSite` mitigates CSRF** on the cookie; and because the access token travels in an
  `Authorization` header — not an auto-sent cookie — request auth is inherently CSRF-safe.
- The access token in memory has a tiny exposure window and vanishes on tab close.
- Trade-offs: a page reload needs a silent-refresh round trip, and cross-site production (frontend
  and API on different domains) requires `SameSite=None; Secure` over HTTPS.

## Alternatives considered

- **Both tokens in `localStorage`**: simplest, but fully XSS-exposed — rejected.
- **Access token in a cookie too**: would make requests cookie-authenticated and reintroduce CSRF,
  requiring anti-CSRF tokens.
- **Session-based auth**: Needs a dedicated shared session store every request must read to identify users. JWT provides auth from signature and, here, carries user id. Instant session revokation is not required in the context of this project.
