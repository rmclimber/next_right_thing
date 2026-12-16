# Content Item Ingestion Contract

The `nrt-<environment>-normalized-content-items` SQS queue accepts one JSON
object per message. The RSS Fetch Lambda is its current producer. When background
processing is explicitly enabled, every 120 minutes EventBridge invokes the non-VPC Source Dispatch Lambda, which uses the
RDS Data API to query active RSS Content Sources and sends one job per source to
`nrt-<environment>-rss-fetch-jobs`. The non-VPC RSS Fetch Lambda retrieves and
normalizes RSS/Atom entries, then sends them to this queue.

Extended message example (producers may omit the two new optional fields):

```json
{
  "user_id": "cognito-sub",
  "content_source_id": "550e8400-e29b-41d4-a716-446655440000",
  "external_id": "feed-guid-or-atom-id",
  "content_type": "article",
  "duration_minutes": null,
  "title": "Example title",
  "url": "https://example.com/post",
  "summary": "Optional summary",
  "published_at": "2026-09-15T12:00:00Z",
  "discovered_at": "2026-09-15T13:00:00Z"
}
```

Required fields are `user_id`, `content_source_id`, `external_id`, `title`,
`url`, and `discovered_at`. `summary` and `published_at` may be omitted or
`null`. For compatibility with older producers, an omitted `content_type`
defaults to `article`; an omitted or explicitly null `duration_minutes` defaults
to `null`. Explicit `content_type` must be one of `article`, `podcast_episode`,
`video`, `research_article`, or `book`; null, unknown, or non-string types are
rejected. Known duration must be a positive JSON integer within PostgreSQL
integer bounds (1 through 2,147,483,647); booleans, fractions, numeric strings,
zero, and negative values are rejected. Invalid values follow the existing
permanent-message acknowledgement policy.

Ordinary RSS/Atom entries retain the existing payload, omitting `content_type`
and `duration_minutes`; Writer supplies `article` and `null` through the defaults
above. RSS Fetch classifies entries with a valid HTTP(S) `audio/*` enclosure as
`podcast_episode` and supplies nullable `duration_minutes`. It uses the first
usable audio enclosure as `url`, the episode description as `summary`, and
GUID/Atom ID, then entry link, then audio URL as identity. iTunes seconds,
`MM:SS`, and `HH:MM:SS` durations are rounded up to whole minutes; malformed,
nonpositive, or out-of-range values are null. Missing or unreliable publication
dates and descriptions are null; entries lacking required fields are skipped.
Entries without a usable audio enclosure keep ordinary article behavior.
Writer does no type inference. `ContentSource.source_type` describes how/where
content is obtained; `ContentItem.content_type` describes what the item is.
Both ordinary and podcast RSS feeds use the existing RSS Content Source API.
See `docs/features/podcast-support/spec.md` for metadata and fallback decisions.
Known duration is durable source metadata; the summary-based Candidate Action
estimate is ephemeral and is never written back into Content Items.

Timestamps must be timezone-aware ISO 8601 values. The message must not
include database-generated IDs, producer-owned created/updated timestamps,
recommendation metadata, Topics, or embeddings.

The Content Item Writer generates `id`, `created_at`, and `updated_at`. It
inserts idempotently by `(content_source_id, external_id)` and verifies that the
referenced Content Source belongs to `user_id` before inserting. Duplicate
messages do not update existing item metadata, including type or duration.

Deploy migration `20261116_0008` before updated writers or API readers. It
backfills all existing items to non-null `article`, leaves duration unknown, and
retains a database `article` default so the old Writer remains compatible. Deploy
the frontend accepting both action names before enabling the new recommendation
response using a separate frontend compatibility release. Already-open browser
tabs must refresh to load that client. During the original shared-contract
rollout, Fetch retained the article payload and needed no ordering relative to
Writer. Podcast Fetch explicitly sends type/duration and must follow deployment
of the extended Writer, since old Writers reject unknown fields. The shared
contract is already deployed; podcast support needs no further migration or
infrastructure change. The updated Writer accepts old queued messages
throughout this rollout. No
Recommendation Event history is rewritten.

Malformed messages and ownership-invalid messages are logged safely and
acknowledged. They do not currently have a dead-letter queue. Transient database
or secret-retrieval failures are reported as partial batch failures and retried
by SQS/Lambda.

The fetch-jobs queue and normalized queue intentionally have no DLQ in this
milestone. Permanent malformed jobs and non-429 HTTP 4xx feed responses are
logged and acknowledged. Network failures, HTTP 429/5xx responses, and failures
to publish normalized items are retried per SQS record. Fetch removes repeated
identities within a poll (keeping the first entry's metadata) and looks up
already-persisted `(content_source_id, external_id)` identities before enqueueing.
Queries use its existing Data API connection and verify both source and User
ownership. Each query accepts at most 100 identities and 16 KiB of encoded identity
JSON, returning small matching ordinals rather than content or IDs. Requests scale
with feed size; no publication-time, newest-ID or arbitrary entry-count cutoff is used.
Exceptional identities too large for that request bound still go to Writer, which
remains the final correctness guard. No feed-state, ETag or conditional GET is used.

An identity is suppressed only after Writer has persisted it. A failed lookup
retries the source record before publishing anything; an ownership-invalid source
is acknowledged without publication. Partial SQS publication has no durable marker:
retry queries persistence again and sends remaining new identities. Writer lag,
concurrent polls and queue redelivery can still produce duplicates; Writer uniqueness
on `(content_source_id, external_id)` preserves insert-only metadata. Health updates
remain secondary telemetry and do not control delivery.

Writer opens connections lazily and reuses one per batch, with at most one
replacement/open retry. Each record commits separately. Statement errors roll
back before the next record; broken connections are discarded and a failed item
is returned in `batchItemFailures`, never replayed internally. Connections close
before return. Batch connections use a 20-second connection timeout and a
five-second statement timeout. The Writer admits a connection/credential attempt
only with at least 35 seconds of Lambda time remaining and checks again after
credential retrieval and before each authentication-refresh connection attempt.
It requires 10 seconds before SQL, and returns the current and remaining records
as partial failures when budget is insufficient. Local calls with no Lambda
context retain the attempt cap without a time check; malformed non-null contexts
fail closed. Admission does not guarantee a wall-clock bound on blocking calls.
See [ADR-0011](adr/adr-0011-writer-cold-database-budget.md).
Authentication may cause one credential refresh/reconnect within an open attempt;
other errors do not trigger secret retrieval. The process credential cache expires
after five minutes and holds at most eight secrets; it never keeps a failed load.

Fetch and Writer log bounded operational counts at INFO in JSON logs: parsed,
new, duplicate-suppressed, published, skipped and failed for each fetch job;
inserted, already-existing, rejected and failed for each Writer batch. Fetch
`failed` is a job outcome, not an item count; `published` counts successful send
responses before any failure. Database/AWS exception diagnostics, content bodies
and credentials are omitted. Duplicate successes are distinct from failed writes.
Writer failures additionally log a fixed stage and category and a validated
SQLSTATE where available, never exception text. `connect` covers credential
retrieval as well as the database connection; it does not identify an Aurora
resume. A persistence ValueError is retried; only message validation ValueError
is acknowledged as malformed.

`EnableBackgroundProcessing` defaults false and disables Source Dispatch, embedding
refresh and both queue mappings. Embedding also requires its separate opt-in.
Deployment must update disabled states on existing resources, not skip ingestion.
The API/database deployment gate is independent. See [deployment](deployment.md)
and [ADR-0010](adr/adr-0010-ingestion-cost-controls.md). Disabling triggers does not
cancel in-flight work, manual function invocations or external producers. Existing
queue retention continues; no purge is performed.

## Source health

RSS Fetch records lightweight operational health on the owned Content Source
through the Aurora RDS Data API. It updates by both `content_source_id` and
`user_id`; a missing source is logged and is never recreated. This is a targeted
non-VPC database operation, like Source Dispatch's source discovery. The
application APIs and Content Item Writer continue to use psycopg through the
VPC.

`healthy` means an HTTP fetch and usable RSS/Atom parse succeeded, including a
valid feed with zero entries. `invalid_feed` means the HTTP request succeeded
but the body could not be parsed as RSS/Atom. `fetch_error` covers network,
timeout, and HTTP failures. Each result records an attempt time; only `healthy`
updates the latest-success time, and it clears the previous error.

Health persistence is secondary telemetry. A Data API failure is logged as an
operational error but does not change SQS acknowledgement or retry semantics:
it cannot cause already-published normalized items to be re-published, and it
does not turn a permanent 4xx feed response into a retry.

## Manual health refresh

Background work is currently intentionally paused. The command below is for a
separately approved reactivation/acceptance window only; it queues work and can
wake Aurora. It does not provide an idle-state check. Both queue consumers must
be explicitly enabled for the complete path to run.

Source Dispatch retries only `DatabaseResumingException` from its active RSS
Content Source read: at most three Data API calls, with waits of 5 and 10 seconds
(15 seconds maximum deliberate sleep). Its Data API client explicitly uses a
2-second connection timeout, 60-second socket read timeout (above the service's
45-second statement timeout), standard retry mode, and one total SDK attempt
per call. Other errors and final resume failures propagate immediately. The
default statement cancellation on Data API timeout remains in effect.

The existing Source Dispatch function timeout is 240 seconds: three 62-second
call allowances + 15 seconds backoff + 30 seconds reserved for SQS + 9 seconds
overhead. A local monotonic read deadline is 210 seconds. Before each read and
sleep, the repository requires enough time for the next full call (including
the proposed sleep) and, when Lambda timing is available, the 30-second reserve.
It rechecks time after sleep and after validating all rows. Contexts without
Lambda timing use the local deadline. Budget exhaustion raises an error.
Admission checks cannot interrupt an in-flight request, and the SQS reserve does
not guarantee completion for arbitrary source counts or slow SQS calls.

The entire source response is validated before any jobs are sent. Missing
`records`, malformed rows/fields and missing configuration fail visibly; only
an explicit empty records list means there are no jobs. Retry messages include
only attempt/delay, not provider error bodies. SQS errors still propagate and
never restart the read/send loop inside the handler. A later invocation or
external retry may duplicate fetch jobs; existing Writer uniqueness remains the
idempotency boundary. See the [resume specification](features/source-dispatch-resume/spec.md)
and [test plan](features/source-dispatch-resume/test-plan.md) for deadline policy
and separate post-release waking-cluster and queue-delivery acceptance.

After deployment, an operator can manually invoke Source Dispatch from their
normal PowerShell session, replacing `dev` with the deployed environment:

```powershell
aws lambda invoke --function-name nrt-dev-source-dispatch --cli-read-timeout 260 --cli-binary-format raw-in-base64-out --payload '{}' source-dispatch-response.json
Get-Content -Raw .\source-dispatch-response.json
```

This emits one fetch job for each active RSS Content Source. The RSS Fetch
Lambda then updates its health on the next queue delivery; the response file
is empty/JSON null on success because the handler has no result payload. Check
the CLI invocation metadata for absence of `FunctionError`, and correlate the
completion/source count in CloudWatch with queue delivery and source health.
A local mocked recovery test or a warm invocation does not establish live
Aurora resume behavior. No AWS CLI operation is performed by Codex.
