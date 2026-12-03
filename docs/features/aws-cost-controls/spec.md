# AWS cost controls specification

Status: implemented and locally validated; cost-first commit/PR authorized 2026-12-03.
Baseline db6c749. Not integrated, deployed or manually validated in AWS.
See [implementation report](implementation-report.md) for evidence and gaps.

Validation update 2026-12-03: all disposable PostgreSQL tests pass on local
PostgreSQL 17.12, including the three compatibility compositions, with zero skips.
See [PostgreSQL validation](postgresql-validation-2026-12-03.md). Cloud deployment
and live acceptance remain pending; background work remains intentionally paused.

## Outcome

Make the verified background-processing pause persist through deployments and remove avoidable credential, connection and duplicate ingestion work before any explicitly approved reactivation. Preserve the existing API, Content Item contracts and stored data.

## Required behavior

- Background processing is explicitly opt-in. A master control defaults false and gates both schedules and both SQS event-source mappings. Master false overrides existing embedding true settings. Missing config cannot silently enable work.
- The paused update changes existing resources to disabled; merely skipping deployments is insufficient. API/database availability remains independently controlled.
- Credential reads are bounded by process cache lifetime/rotation events rather than delivered-item count. Errors are not cached and authentication recovery is bounded. No credentials in logs.
- A Writer batch reuses a connection with correct per-record commit/rollback and failure outcomes. Connections close when the batch ends, retaining Aurora auto-pause.
- Repeated identical feeds do not continuously queue known Content Items. Identity remains source-specific; missing/late dates and changed feed order cannot suppress new items. Partial publish/retry cannot lose new content. Writer retains insert-only idempotency.
- No silent reactivation, data purge, overwrite of duplicate metadata, change to recommendation eligibility/ranking, new external service or dependency.

## Implementation decisions delegated

Choose and document cache TTL, size bound, authentication error handling, bounded batch recovery and exact duplicate-filtering mechanism after code inspection. Quantify external calls, not just storage outcomes. Read the implementation prompt for architectural approval boundaries and pending-slice ownership.

Implemented choices: five-minute/eight-entry LRU credential cache with one
authentication refresh; one lazy Writer connection and at most one replacement
per batch; per-record commit/rollback and five-second batch timeouts; owned-ID
lookups through Fetch's existing Data API repository, chunked to 100 IDs/16 KiB
encoded JSON. Oversized identities reach Writer intact after source ownership
validation. Normal identity lookup failures retry the source before publication.
No durable sent/seen marker is written. Both deployment controls default false,
including embedding; existing ingestion is reconciled to paused even when
database deployment is skipped. Rationale: [ADR-0010](../../adr/adr-0010-ingestion-cost-controls.md).

## Rollout

Keep current cloud pause intact. Deployment remains separately authorized. Before deployment review rendered/template conditions and supplied GitHub Environment values. After approved deployment verify all four components disabled, existing API workflows usable and idle Aurora capacity zero. Re-enabling background work is a separate decision supported by correctness and request-volume evidence; reduced polling alone does not complete this feature.

## Out of scope

DB replacement, networking redesign, zero-cost guarantee, production budget amount not yet supplied by the user, model/ranking improvements, arbitrary feed-entry caps, queue deletion and another session's PR.
