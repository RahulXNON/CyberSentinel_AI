# API conventions

The public API will be versioned under `/api/v1`. Resource names are plural,
lowercase nouns: `GET /api/v1/organizations/{organization_id}/projects`.

Requests use JSON, UTC ISO-8601 timestamps, UUID identifiers, and explicit
Pydantic validation. Pagination uses a cursor and bounded `limit`; filters and
sorting are allow-listed per endpoint. Offset pagination is avoided for volatile
activity feeds.

Errors use RFC 9457 problem-details JSON:

```json
{
  "type": "https://docs.cybersentinel.ai/problems/forbidden",
  "title": "Forbidden",
  "status": 403,
  "detail": "You do not have access to this organization.",
  "request_id": "..."
}
```

Authentication uses short-lived access tokens and rotating refresh tokens in
Sprint 1. Every mutating endpoint requires authorization, validates input,
emits an audit event where relevant, and uses an idempotency key when clients
may safely retry a create/payment operation. OpenAPI is generated from FastAPI
and checked in CI for breaking changes.
