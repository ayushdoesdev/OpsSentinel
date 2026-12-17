# Investigation boundaries

The browser uses same-origin /api requests. Auth routes issue a revocable session cookie. An owner-scoped incident stores the input, service list, occurrence time, optional repository and logs. Runs are append-only investigations under an incident. Each has a sequence of persisted events and a final JSON report. Resolution is a separate operator decision.

- /incidents, /runs and /documents supply dashboard and history queries.
- POST /incidents/{id}/runs queues an in-process graph. GET /runs/{id}/events replays persisted changes over SSE. Reports and PDFs use the same result.
- The supervisor dispatches log, source and knowledge branches. A join assigns citation IDs before ranking. Verification checks evidence and routes weak results through one wider knowledge search. Recommendations and reports remain advisory.
- Demo fixtures enter through the same persistence and orchestration path. Production integrations are server-side only. Separate databases and vector indexes across environments.
