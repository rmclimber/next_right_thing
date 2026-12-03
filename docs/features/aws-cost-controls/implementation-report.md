# AWS cost controls implementation report

Date: 2026-12-02, America/Los_Angeles.
Worktree: `C:/data/rick/projects/next_right_thing/dist/worktrees/aws-cost-controls`.
Branch: `codex/aws-cost-controls`.
Unchanged HEAD/base: `db6c7497f8e116287771229707ada989521aa29c`.

## Delivery status

**Validation update 2026-12-03:** the user authorized disposable local PostgreSQL
testing. Cost-only, cost+Dispatch and all-three suites now pass 275, 298 and 303
tests with **zero skips**, and all templates pass cfn-lint. The isolated PostgreSQL
17.12 container was removed; no app database was used. This supersedes the
PostgreSQL gap in the original implementation evidence below. See
[the PostgreSQL validation report](postgresql-validation-2026-12-03.md). No commit,
merge, push, deployment or cloud background activation occurred.

Implemented locally and uncommitted. Not committed/integrated, deployed or
manually validated against AWS. No AWS CLI command, live worker, application DB
migration, queue purge, background activation, PR, push or new session was run.
The previously user-confirmed live pause was left untouched. Seeded operational
scripts remain unchanged; both were parsed without executing their AWS operations.
No dependency, migration or resource was added. Primary planning files and both
sibling worktrees were read only. Their implementations were not copied.

The short implementation plan was: preserve deployments' pause; bound secret
retrieval; reuse Writer connections with record isolation; filter existing feed
identities through Fetch's existing Data API path; verify and document. Policy
choices stayed within the delegated handoff. [ADR-0010](../../adr/adr-0010-ingestion-cost-controls.md)
records the bounded adaptation; no significant architecture expansion was needed.

## Resulting behavior

- `EnableBackgroundProcessing=false` by default updates Source Dispatch, embedding
  Scheduler and both queue mappings to disabled without removing them. Embedding
  also defaults false and requires both opt-ins. GitHub Environment strings are
  normalized explicitly; absent/false settings cannot enable work. The primary
  development/production entry points share this workflow. Normal ingestion deploy
  still runs with the background master false. If database deployment is disabled,
  an existing ingestion stack is reconciled first with both controls forced false,
  preserving its prior artifact/database parameters; no stack is created on that
  path. AWS errors fail the workflow rather than being treated as an absent stack.
- The shared helper caches credentials for 300 monotonic seconds, at most eight
  secrets, with LRU eviction and serialized loads. Invalid/failed loads are never
  cached. Actual authentication rejection invalidates and permits one refresh/
  reconnect. A failed refreshed credential is evicted; failed refresh does not
  restore the old password. Network/statement errors do not refresh secrets.
- Writer uses ContentItemRepository's lazy batch scope: one healthy connection,
  per-item commit/rollback, at most two connector acquisitions including failed
  opens. Broken connections are discarded; statement failures do not poison valid
  siblings. Each acquisition uses five-second connection and statement timeouts;
  authentication recovery can make up to two driver connection attempts within
  that acquisition. Failed records return through partial batch failures without
  internal replay. Batch connections close before return; standalone repository
  callers and response contracts remain compatible. Duplicate metadata stays
  insert-only and ownership validation remains atomic in the insert SQL.
- Fetch keeps the first entry for each within-poll identity, then queries already
  persisted IDs by source AND User. Each statement handles at most 100 IDs/16 KiB
  of encoded JSON, returning only matching ordinals. It never reads complete source
  history, uses publication-order cutoffs or writes a sent marker. Oversized IDs
  bypass filtering and reach Writer intact; even an all-oversized batch checks
  source ownership. Lookup failure retries the source before any sends. Partial
  publication retries safely; unpersisted sends can repeat, preserving at-least-once
  delivery and Writer's final unique-key guard. No HTTP-validator support is needed
  for correctness, including changed bodies and no-validator feeds.
- JSON INFO logs expose Fetch parsed/new/duplicate-suppressed/published/skipped/
  failed counts and Writer inserted/already-existing/rejected/failed counts.
  `published` counts successful send responses before a failure; Fetch `failed`
  counts the job outcome. Writer failures are distinguishable from duplicates.
  New error logs omit database/AWS exception diagnostics, content and credentials.

## Measured local request counts

These are deterministic boundary fixtures, not AWS measurements or dollar savings.

| Scenario | Observed result |
| --- | --- |
| One cold credential access plus 20 warm accesses | 1 secret retrieval total |
| Same secret at the 300-second expiry boundary | 1 additional retrieval |
| Three five-item Writer batches: cold, warm, expired | 1 DB connection per batch, all closed; cumulative secret reads 1, 1, 2 |
| Mixed five-record Writer batch | 1 connection; 2 inserted, 1 already-existing, 2 permanently rejected, 0 failed |
| Statement failure followed by valid sibling | 1 connection, rollback, only failed record retried |
| Broken connection followed by valid siblings | 2 connector acquisitions; no replay of failed item |
| Five records while DB opens fail | 2 connector acquisitions total; all five records returned for retry |
| Initial three-ID feed; identical persisted feed; mixed/reordered old + two new IDs | normalized queue sends 3, 0, 2; one identity query per poll |
| Body/title changes with old IDs, without HTTP validators | 0 repeat normalized sends after persistence |
| Partial send of a/b/c, with a persisted before retry | retry sends b/c; no new identity lost |
| Two polls before Writer persistence | duplicate sends remain possible and safe |
| Healthy 1,046 short-ID feed | 11 identity statements, plus existing 1 health update, and 1,046 first-poll sends |

At 12 polls/day for 30 days, a 1,046-short-ID source adds 3,960 identity statements
(11 × 12 × 30). This short-ID fixture has request/response payloads below 32 KiB;
long IDs and transport escaping can increase chunk count or billed units. At the current published example rate of
$0.35/million Data API request units this is approximately **$0.0014** for those
lookup units alone, before allowances. This is arithmetic for the stated scenario,
not an account estimate. The existing 360 health statements are additional. AWS
secret authorization/cache behavior, Aurora wake/compute/I/O, SQS, Lambda, retries
and logging are excluded. [AWS pricing](https://aws.amazon.com/rds/aurora/pricing/)
meters Data API payloads in 32-KiB units; verify actual regional billing and volume.

After successful persistence, a repeat-only 30-day scenario would avoid 376,560
normalized sends per such source compared with republishing all 1,046 entries
every poll. This excludes first discovery and concurrent/unpersisted delivery.
It does not establish how much of November's bill this implementation addresses.

## Verification

Used the primary `.venv` read only, with process-local `PYTHONPATH` pointing to
this worktree's `backend`; verified `nrt_backend.__file__` resolved here. No editable
package registrations or installed dependencies changed.

Final full backend run:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'backend'
$env:PYTHONDONTWRITEBYTECODE = '1'
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe -m unittest discover -s backend/tests -v
```

**275 tests ran: 267 passed, 8 skipped, zero failures/errors.** The 32 added
cost tests (8 credential, 11 feed, 5 infrastructure/workflow, 8 Writer) passed in
this final run. Earlier focused runs covered the existing database, Writer,
repository and Fetch tests. The full suite also includes the baseline dispatch,
recommendation and semantic/fallback regressions; sibling changes are not present.

All eight skips explicitly report `NRT_TEST_DATABASE_URL is not set`:

1. Content Item contract migration vertical slice.
2. Pagination boundaries/ties/traversal.
3. Pagination deleted boundaries/new items/current state.
4. Pagination filters/ownership.
5. Embedding refresh PostgreSQL parity.
6. New cost Writer transaction recovery/owned-identity SQL.
7. Podcast fetch/persist/list/recommend/action vertical slice, extended with a
   post-persistence zero-send poll using the actual identity SQL.
8. Semantic cache/migration PostgreSQL vertical slice.

The PostgreSQL tests use isolated schemas and migrations in a supplied disposable
test database. Their skips leave real SQL, transaction recovery and query-plan
behavior unverified here. Do not use application DB settings to fill this gap.

- `cfn-lint 1.60.1 infra/ingestion/ingestion.yaml`: passed, no diagnostics.
- PowerShell AST parsing of `Stop-NrtBackgroundWork.ps1` and
  `Get-NrtIdleDatabaseMetrics.ps1`: zero syntax errors each; no execution.
- `git diff --check`: passed. No frontend files changed; frontend checks were not
  rerun. No separate Python lint/type-check dependency is configured or added.

## Pre-PR compatibility checklist and merge order

**Updated 2026-12-03:** the user selected cost controls first and authorized local
reconciliation/testing only. Fresh isolated-copy results supersede the historical
"no combined-tree validation" statement below: cost-only 275 tests, cost+Dispatch
298, all three 303; eight PostgreSQL skips each, zero failures/errors, and
cfn-lint passed for all three. Nothing was integrated into a branch or deployed.
See [the compatibility review](compatibility-review-2026-12-03.md) for the completed
local checks, exact reproduction command and remaining release checks. The
checklist below is retained as the original handoff; its unchecked boxes are not
the current status. Runtime and final integration acceptance remain pending.

Read the two sibling implementation reports directly. Their earlier test counts
are historical and neither slice is deployed per explicit user confirmation.

- [ ] Choose the integrated base before either PR. Source Dispatch's sibling
  changes `SourceDispatchFunction.Timeout` from 60 to 240 and overlaps
  `infra/ingestion/ingestion.yaml`, ingestion documentation and infrastructure
  assertions. This worktree intentionally retains the base timeout of 60; it
  does not implement or validate the sibling's resume budget.
- [ ] On refresh, retain the master/default-false conditions, both mapping
  `Enabled` expressions, safe embedding default and intended 240-second dispatch
  timeout together. Adapt old always-enabled schedule assertions.
- [ ] Rerun dispatch repository/handler/resume-budget tests, both infrastructure
  suites, all cost tests and cfn-lint on the actual combined tree. Recheck every
  workflow entry point and the database-disabled reconciliation branch.
- [ ] Time explanations have no direct production-file overlap, but the shared
  credential helper affects their execution environment. Rerun recommendation,
  semantic/fallback and disposable PostgreSQL tests on the combined tree. Leave
  that owner's `docs/api-contracts.md` example follow-up with them.
- [ ] Review shared ingestion/deployment/design documentation conflicts manually;
  do not restore an entire old template or document over these controls.
- [ ] Keep all GitHub Environment master/embedding values false through either
  release and independently inspect the four deployed states afterward.

Costs-first integration is reasonable to preserve containment. The dispatch owner
must then refresh and carry the controls forward. Dispatch-first also requires
reapplying both sets of changes before release. No combined-tree validation,
integration or deployment is claimed here. Primary planning/backlog ownership
remains with the primary chat.

## User-run deployment and acceptance, after separate authorization

1. Complete the compatibility review and disposable PostgreSQL tests. Approve
   commit/integration/release separately; a push to main deploys development in
   the existing workflow. Do not trigger the production workflow unintentionally.
2. In each GitHub Environment set `ENABLE_BACKGROUND_PROCESSING=false` and
   `ENABLE_EMBEDDING_REFRESH=false`. Keep `ENABLE_DATABASE_BACKEND=true` for the
   normal existing API/database release. Inspect the generated deployment inputs
   and change set; no resource deletion/replacement or upward min-ACU change is
   part of this slice. New code uses the normal SHA-keyed artifact packaging.
3. If approving only a template pause reconciliation on an EXISTING dev stack,
   the exact normal-PowerShell command from this worktree is:

```powershell
aws cloudformation deploy --stack-name ingestion-dev --template-file infra/ingestion/ingestion.yaml --capabilities CAPABILITY_NAMED_IAM --parameter-overrides EnableBackgroundProcessing=false EnableEmbeddingRefresh=false --no-fail-on-empty-changeset --region us-west-2
```

This retains existing omitted parameters as documented by the
[AWS CLI](https://docs.aws.amazon.com/cli/latest/reference/cloudformation/deploy.html).
It requires that the stack already exists. It does not package/install the new
runtime code; use the approved normal release for that. Return the stack update
result and the four states below, rather than credentials or entire stack outputs.

4. After approved deployment, run these read-only commands in normal PowerShell:

```powershell
aws events describe-rule --name nrt-dev-source-dispatch --query State --output text --region us-west-2
aws scheduler get-schedule --name nrt-dev-embedding-refresh --group-name default --query State --output text --region us-west-2
aws lambda list-event-source-mappings --function-name nrt-dev-rss-fetch --query 'EventSourceMappings[].{UUID:UUID,State:State,Queue:EventSourceArn}' --output table --region us-west-2
aws lambda list-event-source-mappings --function-name nrt-dev-content-item-writer --query 'EventSourceMappings[].{UUID:UUID,State:State,Queue:EventSourceArn}' --output table --region us-west-2
```

Return **DISABLED, DISABLED**, and mappings **Disabled** for the expected fetch-jobs
and normalized-content queues. Empty lists, transitional states or enabled extra
mappings are not acceptance. Mapping IDs are discovered rather than assuming the
old UUIDs survived a release. These reads do not fetch DB credentials or invoke
application workers.

5. Check authenticated browsing, actions and recommendations. Then close the app
   and avoid DB/worker access for 15–20 minutes. Run:

```powershell
.\scripts\Get-NrtIdleDatabaseMetrics.ps1 -Region us-west-2
```

Return per-instance capacity/connection rows for the latest observed interval.
Require sustained recent `ServerlessDatabaseCapacity` min/max/average zero for
every instance. Missing capacity data is inconclusive; missing connection data
while paused can be expected. Nonzero idle capacity needs connection/in-flight/
retry investigation. Do not raise minimum capacity or invoke workers to test idle
behavior. Preserve the original pause backup at
`C:/Users/rm/AppData/Local/Temp/nrt-cost-pause-ccba683e6fa14b2b9f4bf8491e1b0edd`.

6. Only in a separately approved bounded reactivation window, compare two persisted
   feed polls and a mixed old/new poll, Writer counts, secret requests, queue sends,
   errors/retries and Aurora awake time. Recheck paused states and zero capacity
   afterward. Compare subsequent daily actual bills when billing has caught up;
   do not extrapolate from an incomplete day or the earlier 30-event sample.

## Remaining decisions and recommendation

Keep background processing paused. Reactivation is **not yet justified** by mocked
tests: real PostgreSQL validation, combined-slice review, deployed-state/API/idle
acceptance and a bounded live request-volume test remain. The user still needs to
choose an acceptable numerical operating ceiling and refresh cadence before
standing background work is restored. Embedding activation remains a separate
explicit opt-in even after ingestion approval.

Endpoint hours, secret storage, database storage/backup and any other fixed or
retained resource charges remain. API/manual accesses and Data API lookups can
resume Aurora. Queue messages can expire during the pause under existing retention;
no purge, data deletion, exact-once delivery or whole-bill savings claim is made.
