# Security policy

## Reporting a vulnerability

Do not open a public issue. Use GitHub's private vulnerability reporting
("Security" → "Report a vulnerability") or email the maintainers listed in the
repository profile. Include a reproduction, the affected version, and the impact you
believe it has. We aim to acknowledge within three working days.

## Threat model

DeltaSeed is an agent-oriented full-stack low-code framework for SaaS platforms. It assumes:

- The operator controls the host and the reverse proxy.
- Each workspace treats its members as semi-trusted; roles are enforced server-side.
- API keys are bearer credentials owned by exactly one workspace.

Out of scope: denial of service from a legitimately authenticated administrator,
compromised host, or a leaked `DELTASEED_ADMIN_TOKEN`.

## Deploying safely

- Register the first administrator while the API is bound to loopback, or set
  `DELTASEED_BOOTSTRAP_TOKEN`. A network-bound instance with no accounts and no token
  refuses administrative endpoints by design.
- Set `DELTASEED_MASTER_KEY` and keep it in a secret manager. It encrypts provider
  secrets at rest; losing it makes stored secrets unrecoverable, leaking it makes them
  readable.
- Serve over HTTPS and set `DELTASEED_COOKIE_SECURE=true`. Session cookies are
  `HttpOnly` and `SameSite=Lax`.
- Behind a proxy, set `DELTASEED_TRUSTED_PROXY_IPS` so rate limiting and audit fields
  see the real client address instead of the proxy.
- Disable open signup (`DELTASEED_ALLOW_OPEN_SIGNUP=false`) for private products and
  onboard through invitations.
- Back up both the database and the blob directory; they are a pair.

## Built-in controls

- Passwords: PBKDF2-HMAC-SHA256 with per-password salt; minimum length is policy-driven.
- Sessions: opaque server-side tokens, never JWTs, with idle TTL and explicit revocation.
- API keys: shown once, stored as SHA-256 digests, scoped below their creator.
- Passkeys: WebAuthn with signature-counter regression detection.
- Rate limiting on authentication endpoints (in-memory, per client IP).
- SSRF guard for outbound HTTP: DNS results are checked for private ranges, proxy
  Fake-IP blocks and non-public addresses before any request is made.
- Demo mode (`DELTASEED_DEMO_MODE=true`) blocks every administrative write.
