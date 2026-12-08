# Source Dispatch resume test plan

All automated scenarios use fake clients and injected/patched time; no AWS
credentials, network calls or real sleeps. PostgreSQL integration requires
separately confirmed disposable `NRT_TEST_DATABASE_URL` and is not necessary
to exercise Data API resume behavior.

## Read and retry behavior

- **Given** a warm Data API and active RSS Content Sources, **when** dispatch
  runs, **then** one read produces the existing owned fetch-job JSON without sleep.
- **Given** resume errors followed by success, **when** discovery runs, **then**
  the identical read is retried with 5- then 10-second delays, at most three calls.
- **Given** three resume errors, **when** discovery runs, **then** the third
  error propagates, there are only two sleeps and no SQS sends.
- **Given** access denial, SQL/statement failure, throttling, database unavailable,
  socket/connection failure, or an unrecognized exception shape, **when** the
  read fails, **then** the original failure propagates after one call with no sleep.
- **Given** missing database or queue configuration, **when** dispatch runs,
  **then** it fails visibly before a statement/send rather than returning no sources.
- **Given** an explicit empty records list, **when** dispatch runs, **then**
  it completes with no fetch jobs and no retry.
- **Given** a malformed top-level response, missing/invalid records, invalid
  row shape or invalid/empty string column, **when** it is decoded, **then** it
  fails without retry. A valid earlier row followed by a malformed row sends no jobs.

## Time and SDK policy

- **Given** less than 92 seconds of Lambda time, **when** the initial read would
  start, **then** admission fails with no read/sleep/send. Exactly 92 is accepted.
- **Given** insufficient time for a sleep plus a 62-second call and 30-second
  reserve, **when** resume retry is considered, **then** it fails without sleeping.
- **Given** enough budget before sleep but too little afterward, **when** time
  is rechecked, **then** no further call or jobs occur.
- **Given** no Lambda timing method, **when** a fake monotonic clock consumes
  the 210-second read allowance, **then** admission still stops without real sleep.
- **Given** a successful read but less than 30 seconds remaining afterward,
  **when** completion is checked, **then** it fails visibly before returning sources.
- **Given** a mocked boto3/config factory, **when** the repository creates its
  Data API client, **then** timeouts are 2/60 seconds and standard SDK retries
  are explicitly limited to one total attempt.
- **Given** the ingestion template, **when** loaded by regression tests,
  **then** dispatch has a 240-second timeout supporting the documented arithmetic,
  retains its non-VPC placement and 120-minute schedule, and other function
  timeouts remain unchanged.

## Delivery boundaries

- **Given** resume followed by two valid sources owned by different Users,
  **when** recovery completes, **then** there are no sends before the complete
  read and exactly one correctly owned job per returned source in this attempt.
- **Given** successful recovery and a failure sending the second job, **when**
  SQS raises, **then** the error propagates without rereading sources or resending
  the successful first job internally. External retries may duplicate jobs.
- **Given** `None` or a context lacking a callable Lambda timing method,
  **when** a warm local invocation runs, **then** it succeeds using the monotonic
  deadline without requiring Lambda-specific methods.

## Post-release acceptance (separate authorization)

The December 8 refresh also tests the 240-second timeout alongside both
default-false controls, both gated schedules and both queue mappings. Existing
cost-infrastructure tests evaluate absent/false/true combinations and workflow
reconciliation; these remain required compatibility checks.

Background work is intentionally paused. The steps below are for a separately
approved bounded invocation/delivery window; do not enable consumers or schedules
as a side effect of deployment or local testing.

1. Confirm the reviewed code and 240-second function timeout are deployed together.
   Record environment, deployed revision and invocation request IDs.
2. **Waking cluster:** in an approved environment with known active RSS sources,
   allow Aurora to auto-pause naturally without another workload waking it. Invoke
   dispatch once using the command in `docs/content-item-ingestion.md`. Inspect
   the function payload and CloudWatch logs: resume retries have only 5/10-second
   delays, recovery shows the expected source count, and the invocation has no
   `FunctionError`. A warm successful invocation alone does not prove this case;
   absence of a resume error is inconclusive. Record cold/warm status evidence.
3. **Queue delivery:** separately correlate dispatch completion with SQS
   `NumberOfMessagesSent` and RSS Fetch logs/source health for the known source
   IDs and invocation window. Account for concurrent producers/consumers and
   approximate metric counts; queue depth alone cannot prove delivery. Do not
   receive or delete live messages just to inspect them.
4. Confirm valid feed retrieval/health and existing duplicate-safe Writer behavior
   through the normal pipeline. A resume taking longer than the bounded retry
   window must remain a visible failure for operator review, not a claimed pass.

Do not force a pause, alter permissions or break configuration in a shared live
environment for negative tests. Offline failure tests cover those cases. No live
invocation or deployment is authorized by this implementation.
