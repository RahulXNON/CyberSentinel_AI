# Database design

## Core entities

```mermaid
erDiagram
  USERS ||--o{ ORGANIZATION_MEMBERSHIPS : joins
  ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : has
  ORGANIZATIONS ||--o{ PROJECTS : owns
  PROJECTS ||--o{ SCANS : receives
  SCANS ||--o{ FINDINGS : produces
  ORGANIZATIONS ||--o{ AUDIT_LOGS : records
  USERS ||--o{ AUDIT_LOGS : performs
  ORGANIZATIONS ||--o{ SUBSCRIPTIONS : has
```

| Table | Purpose | Key constraints and indexes |
|---|---|---|
| `users` | Identity profile linked to the auth provider subject | unique `auth_subject`; unique normalized email |
| `organizations` | Tenant/account boundary | unique slug; index `created_at` |
| `organization_memberships` | User role inside an organization | unique `(organization_id, user_id)`; index `(user_id, organization_id)` |
| `projects` | Security-scanning and learning scope | index `(organization_id, created_at)`; unique `(organization_id, slug)` |
| `scans` | Immutable scan job metadata/status | index `(project_id, created_at DESC)`; partial index on active statuses |
| `findings` | Normalized scanner results | index `(scan_id, severity)`; dedupe unique `(scan_id, fingerprint)` |
| `audit_logs` | Append-only security and compliance trail | index `(organization_id, occurred_at DESC)`; no update/delete application permissions |
| `subscriptions` | Billing state supplied by Stripe | unique `stripe_subscription_id`; index `organization_id` |

## Conventions

Use UUID primary keys, UTC `timestamptz`, `created_at`, `updated_at`, and a
database-side `updated_at` trigger. Store money as integer minor units with ISO
currency codes. Store controlled state in constrained enums/check constraints.
JSONB is permitted for provider payloads and evolving scanner metadata, but not
for fields that require joins, uniqueness, or reliable filtering.

## Migration policy

Alembic migrations are append-only and reviewed like application code. Each
migration must have a safe rollback plan, lock-impact assessment, and an index
strategy suitable for production data. Create expensive indexes concurrently in
an appropriate non-transactional migration. Never use `create_all()` in an
application startup path.
