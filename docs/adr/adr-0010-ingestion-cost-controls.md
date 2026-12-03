# ADR-0010: Bound repeated ingestion work through existing database paths

Date: 2026-12-02, America/Los_Angeles.

Status: implementation decision within the explicitly delegated cost-control
handoff. Implemented; cost-first commit/PR authorized 2026-12-03. No deployment
or background activation authorized.

## Context

Writer previously fetched credentials and opened a connection per delivery,
including duplicates. RSS Fetch published every normalized entry on every poll.
Storage uniqueness prevented duplicate rows but did not prevent paid requests or
database wake time. The user has verified a live pause that deployments must retain.

## Decision

Evolve the existing helpers, repository and ingestion stack. Add no service,
dependency, schema, connection pool or durable discovery marker.

- A default-false master gates both schedules and both SQS mappings. Embedding
  remains separately opt-in. Update existing resources to disabled; if database
  deployment is skipped, reconcile an existing ingestion stack with both controls
  false and its previous parameters. Keep API/database availability independent.
- Cache up to eight credential sets in process for 300 monotonic seconds, with
  LRU eviction and serialized loads. Failures are not cached. On SQLSTATE 28P01/
  28000, or libpq's explicit password-authentication rejection without SQLSTATE,
  invalidate and refresh/reconnect once. A failed refreshed credential is evicted.
  Other connection/network errors do not refresh secrets. Five minutes bounds
  stale reuse while avoiding per-delivery secret calls; eight entries bounds
  memory without assuming only one secret will ever be used.
- Give ContentItemRepository a batch scope. Reuse one lazy connection, commit/
  rollback each item independently, and allow at most two connector acquisitions
  per batch, including failed opens. A failed item is left for SQS retry, without
  an internal item replay. Use five-second batch connection/statement timeouts.
  A connection-class failure discards the connection; a recoverable statement
  failure rolls back on the same connection. Close before return for auto-pause.
  Existing standalone create/list callers retain their contracts.
- Extend Fetch's existing Data API repository with a source/User-owned lookup of
  requested external identities. Chunk by 100 IDs and 16 KiB of encoded JSON;
  return matching ordinals to bound response size. The existing source/external-ID
  unique key bounds matches. Oversized identities bypass only the optimization,
  reaching Writer intact. Query all normal identities, without date/order cutoffs.
  Suppress only persisted identities and within-poll duplicates. No marker is
  advanced on queue send, so failures and Writer lag cannot lose new content.

## Alternatives and consequences

Conditional HTTP validators alone cannot filter changed feeds full of old entries,
nor feeds without validators. A new seen-item store would introduce persistence,
publication reconciliation and migration complexity. Reading all source history
is unbounded. The chosen bounded read extends the existing non-VPC Data API
exception in ADR-0006; it changes no trust, network or service boundary. The handoff
specifically delegated this option, so no significant architecture expansion or
additional approval is needed for this local implementation.

A 1,046-ID fixture needs 11 identity statements per poll plus the existing health
update. Repeats after persistence send zero normalized messages; overlapping polls
before persistence can still send duplicates. Lookups can wake Aurora and fail;
lookup failure retries the source before publication. Data API uses its existing
secret authorization; no promise is made about internal AWS secret-cache behavior.
Writer's uniqueness remains the final guard, retaining duplicate metadata.

The master controls automatic triggers, not direct manual invocation, API access,
in-flight work or external producers. Keep the pause until a separately approved
operational acceptance window. Mocked counts do not establish dollar savings.
