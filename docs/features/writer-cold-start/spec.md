# Writer cold database handling and safe diagnostics

Status: implemented locally 2026-12-16 at baseline `754250e`; release and live
acceptance remain pending. See [ADR-0011](../../adr/adr-0011-writer-cold-database-budget.md).

## Problem and outcome

The controlled ingestion test saw a Writer record fail while Aurora capacity
was rising from zero. The five-second Writer connection timeout is consistent
with that timing; the exception was suppressed, so the cause remains unproven.
See [investigation](../aws-cost-controls/writer-failure-investigation.md).

Give a cold database a bounded opportunity to accept a connection, and produce
useful, safe failure diagnostics. Successful warm batches retain connection
reuse and per-record commits. Unsuccessful records remain eligible for normal
SQS redelivery. Existing resources, architecture, ownership and data contracts
remain in place; no new dependency, schema, queue or service is proposed.

## Proposed policy

- Change only the Writer batch connection timeout from 5 to **20 seconds**;
  retain the 5-second statement timeout. This is a proposed bound, not a claim
  that all Aurora resumes complete in 20 seconds. Do not increase Aurora minimum
  capacity or leave a connection open between invocations.
- Preserve at most two connection acquisitions per batch, including failed opens,
  and the existing bounded authentication-refresh behavior. Do not replay a
  record internally after a failed connection, statement or commit: return its
  message ID in `batchItemFailures`, so SQS can retry it. Subsequent records may
  use the remaining acquisition if budget permits. Invalid and ownership-invalid
  records keep their existing acknowledgement behavior.
- Keep the existing 60-second Lambda timeout and 180-second queue visibility as
  the initial proposal. Before starting a connection acquisition, require at least
  **35 seconds** remaining from the Lambda context: 20 seconds for the connection,
  5 seconds for credential retrieval allowance, and 10 seconds for statement,
  commit, cleanup and returning the batch result. Before beginning each record
  on an existing connection, require at least **10 seconds** remaining. Exact
  boundaries are admitted. If insufficient, do not start that work; mark the
  affected record and all remaining records as failed and return the partial
  response. Do not consume an acquisition when budget admission fails.
- The credential allowance is an admission estimate, not a strict wall-clock
  guarantee: SDK retries, DNS, credential refresh, SQL/commit and network calls
  can exceed estimates, and libpq may perform more than one address attempt.
  An in-flight blocking operation cannot be interrupted by the admission check;
  Lambda remains the hard bound. Verify the authentication-refresh path does not
  silently multiply a 20-second connection budget beyond the reserve; if it does,
  constrain the path or revise the timeout/visibility together before proceeding.
  Do not present a hard total-duration guarantee that the drivers cannot provide.
- Real Lambda context must provide `get_remaining_time_in_millis`; define a
  deterministic test seam and explicit fallback for local/non-Lambda invocation.
  A missing timing method must never silently disable the batch's attempt limit.
  Prefer failing closed if remaining time cannot be determined in production.
- Emit a bounded, allowlisted stage and category for retryable failures, e.g.
  stage `credentials`, `connect`, `statement`, `commit`, `budget`, or `unknown`;
  category `timeout`, `connection`, `authentication`, `database`, `dependency`,
  or `unknown` only when justified by structured evidence. An OperationalError
  without a reliable discriminator must not be called an Aurora resume error.
  A SQLSTATE may be emitted only when validated as a five-character alphanumeric
  code. Never log exception messages, SQL, payloads, credentials, secret ARNs,
  hostnames, signed URLs or arbitrary exception fields. Preserve existing counts.
  If precise stage cannot be identified safely, emit `unknown` rather than infer.
- Keep existing `ReportBatchItemFailures`, ownership checks, insert-only unique
  identity, batch size/concurrency and default-false background/embedding gates.
  No change to Fetch, Source Dispatch, ranking or recommendation behavior.

## Time and delivery tradeoff

The 20-second timeout trades a bounded longer cold attempt for fewer immediate
failures; it may still be too short for a real resume. A second 20-second open
can be admitted only when the remaining-time check allows it. Five-second
statement limits do not bound transaction commit, credential SDK overhead or
total wall time, so admission and partial failures reduce rather than eliminate
hard-timeout risk. Concurrent batches may each wait and increase awake compute;
the existing maximum concurrency of two remains. Subsequent SQS deliveries may
still repeat until the database is ready or messages expire under existing queue
retention. Do not claim guaranteed delivery or exactly-once processing.

The policy modifies ADR-0010's explicit five-second Writer connection choice
and requires a short superseding ADR if adopted; it does not introduce a new
service or architectural boundary. Review credential-refresh timing, Lambda
context fallback, and the 35/10-second thresholds during implementation; if
these cannot be met without a significant architectural change, stop and seek
approval as required by AGENTS.md.

## Plan and acceptance

1. Verify driver, SDK and authentication-refresh time budgets and implement the
   smallest change in existing Writer/repository/database abstractions.
2. Test cold connection recovery, exhaustion, deadline boundaries, mixed batches,
   redaction and existing credential/transaction behavior per [test plan](test-plan.md).
3. Update the ingestion contract, operational guidance and superseding ADR;
   report local test evidence and any uncertainty. Do not change runtime state.
4. Separately plan and obtain explicit approval for deployment and a bounded
   waking-cluster/SQS acceptance window, with idle-cost checks afterward.

Open empirical question: actual wake latency and whether the test demonstrates
automatic SQS redelivery. Live success and cost savings cannot be inferred from
local mocks. Background schedules and mappings stay disabled until a separate
reactivation decision.
