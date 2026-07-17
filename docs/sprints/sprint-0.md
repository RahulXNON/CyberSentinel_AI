# Sprint 0 — Foundation

## Objectives

Establish a maintainable project shape, agree the system boundaries, define the
initial data model and API rules, and make local PostgreSQL/Redis development
repeatable. No end-user authentication, scanner, or AI agent is built in this
sprint.

## Why this sprint exists

Security-sensitive SaaS failures often begin as shortcuts: tenant ownership is
not modeled, jobs run inside web requests, or infrastructure has undocumented
defaults. The decisions in this sprint create guardrails before features add
cost and complexity.

## Deliverables

- Modular-monolith architecture and trust-boundary documentation.
- Initial normalized data model and migration policy.
- REST, validation, error, and pagination conventions.
- Local PostgreSQL and password-protected Redis Compose stack.
- Secret-safe `.env.example` and repository ignore rules.

## Folder structure

```text
CyberSentinel AI/
├── apps/
│   ├── api/            # Reserved for FastAPI in Sprint 1
│   └── web/            # Reserved for Vite/React in Sprint 1
├── docs/
│   └── sprints/
├── infra/
│   └── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

## Test checklist

1. Copy `.env.example` to `.env` and set strong local development passwords.
2. Run `docker compose -f infra/docker-compose.yml config` to validate Compose
   interpolation and syntax.
3. Run `docker compose -f infra/docker-compose.yml up -d`.
4. Confirm both health checks report healthy with
   `docker compose -f infra/docker-compose.yml ps`.
5. Shut down with `docker compose -f infra/docker-compose.yml down`.

## Common mistakes

- Committing `.env`, database dumps, private keys, or access tokens.
- Treating an organization ID from the URL as authorization.
- Putting long scans or AI calls directly in a request handler.
- Storing queryable relational data exclusively in JSONB.
- Starting microservices before module boundaries and operational needs are real.

## Attacker perspective

Attackers enumerate predictable IDs, replay webhooks, submit malicious
repositories, poison AI retrieval sources, and look for exposed Redis or
PostgreSQL instances. The baseline mitigates these through UUIDs plus
authorization, signature verification (to be implemented with webhooks),
isolated workers, retrieval provenance, and private production networking.

## Exercises

1. Draw the request path for a repository scan and label every trust boundary.
2. Write three tests that would catch an IDOR vulnerability in a project API.
3. Propose a retention period for audit logs and explain the compliance tradeoff.

## Assignment

Create a free Supabase development project and record only its non-secret URL,
region, and project purpose in your private engineering notes. Do not add keys
to Git. We will connect it through environment variables in Sprint 1.

## Interview questions

1. Why can a modular monolith be safer than microservices for an early SaaS?
2. What makes a multi-tenant query safe against IDOR?
3. Why should a security scanner run asynchronously and in isolation?
4. When is JSONB a poor choice in PostgreSQL?

## Suggested commit

`chore: establish CyberSentinel sprint zero foundation`

## Next sprint preview

Sprint 1 implements FastAPI and React bootstrapping, managed authentication,
JWT verification, session handling, organization membership, and RBAC tests.
