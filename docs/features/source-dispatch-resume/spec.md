# Source Dispatch Aurora resume handling

Original implementation: 2026-12-01 at `db6c749`.
Refreshed 2026-12-08 against main `c7f4759` on `codex/source-dispatch-resume`.
Status: locally validated; commit/PR authorized 2026-12-08. Not integrated,
deployed or manually validated in AWS. No merge or deployment is authorized.
The integrated cost controls remain intact, including both default-false controls,
both gated schedules and both gated SQS mappings. The only template change against
this refreshed base is Source Dispatch's intended timeout of 240 seconds.

## Problem and scope

Source Dispatch historically failed its active RSS Content Source read with
`DatabaseResumingException`. Current live reproduction is unverified. A paused
Aurora cluster should have a bounded opportunity to wake within the same
invocation, before any fetch jobs are sent.

Keep the targeted non-VPC RDS Data API exception from ADR-0005, the active/RSS
SQL predicates, User ownership, fetch-job JSON and 120-minute schedule. This is
a local retry/configuration change within the existing repository and handler;
it introduces no architectural change or ADR, dependencies, schema, resources,
networking, permissions, or persistent retry mechanism. Recommendation and
embedding paths remain outside this feature.

## Retry and error policy

- At most three `ExecuteStatement` calls per handler attempt: initial read and
  up to two retries. Retry only the AWS error shape
  `error.response["Error"]["Code"] == "DatabaseResumingException"`.
- Wait exactly 5 seconds after the first resume error and 10 seconds after the
  second, subject to budget checks. Total deliberate sleep is at most 15 seconds;
  no jitter or final sleep. Clock and sleep are injectable for deterministic tests.
- Explicit Data API SDK configuration: connection timeout 2 seconds, socket read
  timeout 60 seconds, retry mode `standard`, `total_max_attempts=1`. The application
  loop owns retries; SDK defaults or `AWS_MAX_ATTEMPTS` cannot multiply them.
- Any other error, including access/SQL/configuration errors, statement/socket
  timeouts, throttling and unavailable-database errors, propagates immediately.
  Exhaustion re-raises the final resume error. Do not log provider error bodies
  in retry messages; log only attempt and delay.
- Validate a response object containing an explicit list of `records`, every
  three-column row, and every nonempty string field (`id`, `user_id`, `url`)
  before returning sources. Missing `records` is malformed, not zero sources.
  An explicit empty records list retains the successful no-job behavior.
- Missing cluster ARN, secret ARN, database name or queue URL fails visibly.
  No read failure, malformed response or budget exhaustion becomes an empty
  source list. No SQS client/send starts before the entire successful read is
  validated and its completion budget checked.

## Execution budget

Change only `SourceDispatchFunction.Timeout` from 60 to **240 seconds**.
The old timeout cannot accommodate even a conservative complete 62-second call
and a dispatch reserve. A five-minute worker policy is unnecessary here.

The Data API has a 45-second server statement timeout. Keep its default
`continueAfterTimeout=false`; do not change database/session settings or add
another query. The 60-second socket read timeout exceeds that server timeout
and allows time for the service response. See the
[AWS timeout guidance](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/data-api-timeouts.html).

The conservative admission arithmetic is:

| Component | Seconds |
| --- | ---: |
| Three calls, each 2 connection + 60 socket read | 186 |
| Backoff, 5 + 10 | 15 |
| SQS initialization/sends reserve | 30 |
| Initialization, decoding, logging and other overhead allowance | 9 |
| Existing function's new timeout | **240** |

Set a monotonic read deadline 210 seconds after starting source discovery
(201 call/backoff + 9 overhead), including local contexts. Before every call,
require at least 62 seconds left on that deadline. Before sleeping, require the
entire sleep plus another 62-second call. Recheck after sleeping by entering
the next attempt. If Lambda context provides callable
`get_remaining_time_in_millis`, independently require the same work allowance
plus 30 seconds for dispatch. Thus a call needs at least 92 seconds of Lambda
time; the two sleeps need at least 97 and 102 seconds respectively. Exact
thresholds are allowed. After decoding all rows, recheck the read deadline and
at least the 30-second Lambda reserve. Budget failure raises `RuntimeError`.

`None` or a context without a callable Lambda timing method uses only the local
monotonic deadline, attempt cap and configured SDK timeouts. No simulated
Lambda time or extra local sleep is invented. An in-flight synchronous request
cannot be interrupted by this guard. Socket timeouts are not an absolute
wall-clock guarantee (for example, DNS/credential/service overhead can exceed
allowances); later admission checks fail closed and Lambda remains the hard
outer bound. The 30-second reserve is an opportunity for normal SQS delivery,
not a guarantee for arbitrary source counts or slow/default-retrying SQS calls.

AWS documents the resume error and recommends a delayed retry in the
[ExecuteStatement reference](https://docs.aws.amazon.com/rdsdataservice/latest/APIReference/API_ExecuteStatement.html).
The [SDK configuration reference](https://docs.aws.amazon.com/botocore/latest/reference/config.html)
defines `total_max_attempts=1` as a single request with no retry.

## Dispatch and delivery semantics

Automatic background work remains paused by default. This retry policy does not
enable either schedule or queue consumer and does not bypass the embedding opt-in.
Any future live invocation/queue acceptance window requires separate approval;
keep the master and embedding controls false during ordinary deployment review.

After a complete successful read, send the existing job once per returned
source in that handler attempt, with `user_id`, `content_source_id` and `url`.
Do not retry the handler or SQS send loop internally. SQS failure propagates,
including after earlier successful sends. An external/asynchronous retry or
later scheduled invocation may repeat jobs; this feature provides no
exactly-once delivery guarantee. Writer's existing insert-only uniqueness by
`(content_source_id, external_id)` remains the ingestion idempotency boundary.

## Implementation plan and decisions

1. Extend the existing dispatch repository with the narrow resume loop,
   deliberate SDK settings and injected deadline/sleep handling.
2. Forward an available Lambda timing method from the existing handler and
   adjust only its function timeout to support the budget above.
3. Cover successful recovery, visible failures, deadline admission and delivery
   boundaries with offline tests; run affected infrastructure and backend checks.
4. Update ingestion operations and record evidence, remaining risks and separate
   waking-cluster/queue acceptance in this feature directory.

The handoff delegates these bounded policy choices. No unresolved architectural
or product-scope ambiguity blocks implementation. Current cluster wake latency,
source volume and real queue delivery remain empirical acceptance questions.
