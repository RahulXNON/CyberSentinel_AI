# Architecture

## Intent

CyberSentinel AI is a multi-tenant SaaS. Tenant isolation, auditable security
actions, and safe asynchronous processing are foundational requirements—not
features added later.

## System context

```mermaid
flowchart LR
  Browser[React web client] -->|HTTPS / REST / WebSocket| Edge[Nginx / API gateway]
  Edge --> API[FastAPI modular monolith]
  API --> DB[(PostgreSQL / Supabase)]
  API --> Cache[(Redis)]
  API --> Queue[Celery queue]
  Queue --> Worker[Celery workers]
  Worker --> DB
  Worker --> AI[OpenAI / agent services]
  Worker --> Integrations[GitHub, Jira, Stripe]
```

## Initial design

Start as a modular monolith: one API deployable with isolated domain modules,
one worker deployable, and one web client. This keeps transactions, access
control, and debugging simple while preserving module boundaries for future
service extraction. We will not introduce microservices until independent
scaling, ownership, or reliability requirements prove the need.

The API is organized by domain: `identity`, `organizations`, `projects`,
`scans`, `learning`, `ai`, `billing`, `notifications`, and `audit`. Each domain
owns its routers, schemas, services, repositories, and tests. Routers only
translate HTTP; services enforce business rules; repositories handle persistence.

## Tenant boundary

Every tenant-owned record includes `organization_id`. API authorization derives
the organization from a verified membership, never from a client-supplied ID
alone. Queries must filter by the authorized organization before fetching an
individual record. PostgreSQL row-level security is planned as defense in depth
when Supabase becomes the managed database in Sprint 1.

## Async work

Scanning repositories, generating reports, indexing documents, and calling AI
models run as Celery tasks. HTTP requests create an immutable job record and
return promptly. Workers use idempotency keys, bounded retries, dead-letter
handling, structured logs, and a least-privilege integration token.

## Trust boundaries

Untrusted inputs include browser requests, uploaded source archives, webhook
payloads, repository content, and retrieved RAG documents. Scanner execution
must occur in isolated, resource-constrained workers without production
credentials or host filesystem access. AI output is untrusted content and must
not directly trigger tools, authorization decisions, or code execution.
