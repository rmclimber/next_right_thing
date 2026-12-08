# Source Dispatch resume implementation report

This is the historical December 1 implementation report. The December 8 refresh
against integrated cost controls is recorded in
[the refresh report](refresh-report-2026-12-08.md); it supersedes the old base,
worktree and PostgreSQL validation gaps below. Release/live acceptance remains
pending, and the refreshed changes are uncommitted.

Date: 2026-12-01, America/Los_Angeles.
Worktree: `C:/Users/rm/.codex/worktrees/ab7e/next_right_thing`.
Baseline/unchanged HEAD: `db6c7497f8e116287771229707ada989521aa29c`, detached.

## Delivery status

- **Implemented locally:** bounded Data API resume recovery, deadline admission,
  stricter complete-response validation, focused regression tests and documentation.
- **Committed/integrated:** no; all changes are uncommitted in this worktree.
- **Deployed:** no; no deployment, database migration or live invocation performed.
- **Manually validated in AWS:** no. The original failure is historical and its
  current reproduction remains unverified. Offline tests do not prove real
  Aurora wake-up or SQS/worker delivery.

The initial checkout was clean and matched the assigned baseline. Registered
worktrees were the primary checkout and the two assigned implementation worktrees.
Read primary planning context without editing it. No other session's files,
shared planning/design documents, dependencies, lockfiles or workflows changed.
The canonical implementation prompt was copied only into this feature directory;
SHA-256 hashes match: `A04E4FF291C65AB197E4F75EB65FE14B7151B57EF10392D84EB395EA3041E710`.

## Behavior and policy

The existing Source Dispatch repository now retries only the structured
`DatabaseResumingException` error. There are at most three source-read calls,
with 5- and 10-second waits and no final sleep. Permanent/unrecognized failures,
malformed responses and missing configuration remain visible. Exhaustion
re-raises the final AWS error; insufficient time raises `RuntimeError`.

The handler forwards an available Lambda remaining-time callback. The repository
checks its own monotonic deadline and Lambda time before calls and sleeps, checks
again after sleep, and verifies the completion reserve after decoding all rows.
Local contexts without a callable Lambda method use the local deadline. All rows
must validate before SQS initialization/sends; missing `records` no longer means
zero sources, and empty/non-string fields are rejected. An explicit empty list
still completes with no jobs.

The active/RSS SQL, User ownership, fetch-job JSON, schedule, queue send loop and
SQS failure propagation are preserved. No entire-handler or partial-send retry
was added. Existing downstream insert-only ingestion remains unchanged.

### Timeout arithmetic

The only infrastructure change is `SourceDispatchFunction.Timeout: 60 -> 240`.
Data API SDK settings are now explicit: 2-second connection timeout, 60-second
socket read timeout, `standard` mode and `total_max_attempts=1`, preventing nested
SDK retries. The socket timeout exceeds the service's 45-second statement timeout;
default statement cancellation remains enabled. No server settings were changed.

`3 * (2 + 60) + (5 + 10) + 30 + 9 = 240 seconds`:
186 seconds of calls, 15 seconds of waits, 30 seconds reserved for normal SQS
work, and 9 seconds of overhead. Source discovery's local monotonic allowance
is 210 seconds. Each next call requires 62 seconds of read allowance and, with
Lambda context, at least 92 seconds total. Before sleeps the total thresholds
are 97/102 seconds; after decoding the Lambda reserve must still be 30 seconds.

These routine bounded choices were delegated by the handoff. The implementation
stays within ADR-0005's existing component boundary; no architectural change or
additional ADR is required. The full rationale and AWS reference links are in
[the specification](spec.md).

## Changed files

| File | Change |
| --- | --- |
| `backend/nrt_backend/lambdas/source_dispatch/repository.py` | Narrow retry loop, explicit SDK configuration, injectable clock/sleep, deadline/reserve guards, complete response validation. |
| `backend/nrt_backend/lambdas/source_dispatch/handler.py` | Forward callable Lambda remaining-time method; preserve send behavior. |
| `backend/tests/test_source_dispatch_repository.py` | Resume/exhaustion/permanent failures, malformed results/configuration, local/Lambda timing and client settings. |
| `backend/tests/test_source_dispatch_handler.py` | Real repository with fake AWS boundaries; no sends before full read, correct recovery jobs, missing/malformed inputs and partial SQS failure. |
| `backend/tests/test_source_dispatch_infrastructure.py` | Focused timeout arithmetic and existing schedule/network/function-timeout boundaries. |
| `infra/ingestion/ingestion.yaml` | Only the existing dispatch function timeout, 240 seconds. |
| `docs/content-item-ingestion.md` | Exact retry/failure/budget policy and manual invocation expectations. |
| `docs/features/source-dispatch-resume/implementation-prompt.md` | Unmodified canonical handoff copy. |
| `docs/features/source-dispatch-resume/spec.md` | Scope, implementation plan, decisions and full budget policy. |
| `docs/features/source-dispatch-resume/test-plan.md` | Given/When/Then cases and separate live acceptance steps. |
| `docs/features/source-dispatch-resume/implementation-report.md` | This evidence and handoff. |

## Verification

Used the existing `C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe`
(Python 3.12.13) without changing its packages or editable registration. Set
process-local `PYTHONPATH` to this worktree's `backend`; both `nrt_backend.__file__`
and the dispatch repository path were verified to resolve in this worktree.
Removed `NRT_TEST_DATABASE_URL` from each test process, since no disposable
database was explicitly confirmed. No credentials or connection strings printed.
All AWS boundaries were mocked and retry time was fake; no AWS CLI/cloud calls
or real retry sleeps were used.

From this worktree in PowerShell, the setup for the Python test commands was:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'backend')
Remove-Item Env:NRT_TEST_DATABASE_URL -ErrorAction SilentlyContinue
```

### Dispatch tests

```powershell
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe -m unittest discover -s backend/tests -p 'test_source_dispatch*.py' -v
```

**Passed: 35 tests, zero skips/failures** (includes the new focused infrastructure
test). Demonstrates recovery only after complete validation, one job per source
in that handler attempt, visible exhaustion/permanent/deadline failures, no
unintended retry of SQS dispatch, explicit 2/60-second SDK policy and fake-time
deadline behavior.

### Existing ingestion infrastructure checks

```powershell
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe -m unittest discover -s backend/tests -p 'test_embedding_refresh_infrastructure.py' -v
```

**Passed: six tests, zero skips/failures.** Existing resource/schedule/permission
and deployment regression assertions remain valid.

### Full backend suite

```powershell
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe -m unittest discover -s backend/tests -v
```

**Passed once: 265 tests run, 258 passed, seven PostgreSQL tests skipped.**
All skips explicitly say `NRT_TEST_DATABASE_URL is not set`: legacy Content Item
contract migration (one), Content Items pagination (three), embedding refresh
(one), podcast pipeline (one) and semantic relevance (one). No PostgreSQL
integration pass is claimed. Local ignored output is retained in
`dist/source-dispatch-resume/backend-tests.log`.

### CloudFormation lint

```powershell
& C:/data/rick/projects/next_right_thing/.venv/Scripts/cfn-lint.exe infra/ingestion/ingestion.yaml
```

**Passed: exit 0, no diagnostics.** An initial `python -m cfnlint` attempt failed
because the installed package has no `__main__`; the installed executable above
was then used successfully. No installation/dependency change was needed.

### Whitespace and scope

`git diff --check` passed. Final status contains only this slice's eleven files;
the handoff hashes match, HEAD is unchanged, and no files are staged.

## Remaining risks and acceptance

- Aurora may take longer to wake than the bounded retry window. Such invocations
  intentionally fail visibly; no new persistent recovery mechanism is introduced.
- Admission guards cannot interrupt an in-flight synchronous request. Socket
  settings plus margins do not guarantee all wall-clock overhead fits; Lambda is
  the hard outer bound and later checks prevent starting unaffordable work.
- The 30-second reserve does not guarantee all sends for arbitrary source counts
  or slow/default-retrying SQS calls. A later invocation may repeat jobs after
  partial dispatch. This feature makes no exactly-once delivery claim.
- Real SDK wire behavior, real PostgreSQL integration, live Aurora wake-up and
  SQS/RSS Fetch delivery remain unverified. The local environment lacks boto3/
  botocore; the SDK factory is tested through mocks, using the same dynamic
  import pattern already used by the Lambda.

After separate release/invocation authorization, deploy code and the timeout
together. Follow the [test plan](test-plan.md#post-release-acceptance-separate-authorization)
as two distinct checks: a naturally paused/waking cluster, then correlated queue
delivery/worker health. Do not force-pause a shared database or consume/delete
queue messages for inspection. Record environment, deployed revision, request
IDs, observed retry count/delays, completion count and duration.

Example operator commands for normal PowerShell, after deployment (replace `dev`
with the approved environment; these commands were **not** run here):

```powershell
aws lambda get-function-configuration --function-name nrt-dev-source-dispatch --query '{Timeout:Timeout,LastModified:LastModified,CodeSha256:CodeSha256}'
aws lambda invoke --function-name nrt-dev-source-dispatch --cli-read-timeout 260 --cli-binary-format raw-in-base64-out --payload '{}' source-dispatch-response.json
Get-Content -Raw .\source-dispatch-response.json
aws logs tail /aws/lambda/nrt-dev-source-dispatch --since 15m --format short
aws logs tail /aws/lambda/nrt-dev-rss-fetch --since 15m --format short
$dispatchWindowEnd = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
$dispatchWindowStart = (Get-Date).ToUniversalTime().AddMinutes(-15).ToString('yyyy-MM-ddTHH:mm:ssZ')
aws cloudwatch get-metric-statistics --namespace AWS/SQS --metric-name NumberOfMessagesSent --dimensions Name=QueueName,Value=nrt-dev-rss-fetch-jobs --start-time $dispatchWindowStart --end-time $dispatchWindowEnd --period 60 --statistics Sum
```

Expected evidence: deployed timeout 240 and identified code version; no
`FunctionError` in invocation metadata; empty/JSON-null handler result on success;
bounded resume messages followed by source-count completion for an actually
waking cluster; correlated SQS sends and RSS Fetch health for the expected source
IDs. Queue metrics are approximate and concurrent producers/consumers must be
accounted for. A warm invocation without a resume error leaves waking-cluster
acceptance unproven. Return redacted invocation metadata and relevant operational
log/count evidence, not secret values, credentials, or feed/job bodies.
