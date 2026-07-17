# Security baseline

## Non-negotiable controls

- HTTPS everywhere; HSTS and secure response headers at the edge.
- Secrets only through environment injection or a managed secret store; never
  committed, logged, embedded in images, or returned by APIs.
- Argon2id password hashing if local credentials are ever used; prefer a proven
  managed identity provider initially.
- Authorization on every request, enforced server-side from membership and role.
- Rate limits on authentication, webhook, AI, and scan-trigger endpoints.
- Structured logs with request IDs and audit events, redacting tokens,
  passwords, source code, and sensitive findings.
- Dependency pinning, automated vulnerability scanning, and signed CI artifacts.
- Isolated scanner containers with CPU/memory/time limits and no host mounts.

## Threats to address early

Broken access control is the most important SaaS risk: IDOR occurs when a route
loads a project by ID without first scoping it to the caller's organization.
Prompt injection is expected in repositories and RAG documents; model text
cannot override system policy or select arbitrary tools. SSRF is relevant to
repository imports and integrations; outbound destinations must be allow-listed
and private-address ranges blocked.

## Incident-ready behavior

Security-relevant mutations are auditable. Authentication failures, privilege
changes, API key events, integration changes, exports, and scan execution are
logged with actor, organization, target, outcome, request ID, and timestamp.
Logs are append-only and access-controlled.
