# Project status

Last updated: **2026-12-07, America/Los_Angeles**. This snapshot separates
repository evidence, user-reported deployment and outstanding validation.
Read [decisions](DECISIONS.md) and [backlog](../features/backlog.md) next;
document precedence remains in [AGENTS.md](../../AGENTS.md).

## Current integration and acceptance — 2026-12-07

Integration baseline: `main` / `origin/main` at
`2dd817088ca37fc25730d095e9802c68c460125e`. This refresh is on
`codex/refresh-planning-status`; the user authorized only the three planning
files, a documentation commit/PR and relocation of the raw exports. No merge,
new deployment or background activation is authorized by this refresh.

| Slice | Implemented / committed / integrated | Deployment evidence | Manual acceptance |
| --- | --- | --- | --- |
| AWS cost controls | Implemented and committed as `d3f616e`; [PR #40](https://github.com/rmclimber/next_right_thing/pull/40) merged by the user on 2026-12-07 as `2dd8170`. Local main was fast-forwarded to that commit. | GitHub's [development workflow](https://github.com/rmclimber/next_right_thing/actions/runs/47837349400) completed successfully for `2dd8170`, including migration, ingestion and API deployment steps. Production job skipped. | Post-deployment trigger states, sustained zero idle capacity, API behavior and billed savings have not been independently revalidated. |
| Source Dispatch Aurora resume handling | Implemented locally and uncommitted in `C:/Users/rm/.codex/worktrees/ab7e/next_right_thing`, based on `db6c749`. Not included in cost-controls main. | Not deployed per the user's last confirmation; no subsequent integration evidence. | Aurora resume timing and real queue delivery remain pending. |
| Truthful recommendation time explanations | Implemented locally and uncommitted in `C:/Users/rm/.codex/worktrees/52c2/next_right_thing`, based on `db6c749`. Not included in cost-controls main. | Not deployed per the user's last confirmation; no subsequent integration evidence. | Live wording, persisted event agreement and historical-event checks remain pending. |

- Integrated cost controls preserve a default-false background master across both
  schedules and both SQS mappings, retain a separate default-false embedding
  opt-in, bound credential caching/rotation recovery, reuse Writer batch
  connections with transaction recovery, and suppress persisted identities
  before repeat queue publication. No ranking/Goal/duration changes were included.
  See [spec](../features/aws-cost-controls/spec.md) and
  [ADR-0010](../adr/adr-0010-ingestion-cost-controls.md).
- **Real PostgreSQL validation completed 2026-12-03:** cost-only **275 passed**,
  costs + Dispatch **298 passed**, all three changes **303 passed**; zero skips
  or failures in every copy, and cfn-lint passed for all three templates. The
  eight formerly skipped database tests include pagination, ownership, actual
  known-ID SQL, Writer rollback recovery, podcast/history and semantic caches.
  PostgreSQL 17.12 ran in an isolated loopback-only disposable container; it was
  removed afterward. The app DB was never used. These are historical local
  results, not tests rerun during this documentation refresh or AWS acceptance.
  See [validation report](../features/aws-cost-controls/postgresql-validation-2026-12-03.md).
- Compatibility was checked in disposable copies; sibling worktrees were not
  edited or merged. Dispatch's later refresh must preserve the pause conditions
  and both mapping gates while carrying its intended 240-second timeout. Cost-only
  main retains the 60-second timeout. Explanations must retain the shared-helper
  regressions and their owner's `docs/api-contracts.md` example follow-up.
  See [compatibility review](../features/aws-cost-controls/compatibility-review-2026-12-03.md).
- Automatic development deployment after the user's merge is established by
  workflow/job metadata read as `rmclimber` on 2026-12-07. No AWS CLI or manual
  deployment was run by Codex. Workflow success does not prove the live four
  disabled states, Aurora pause, successful rotation or whole-bill savings.
- Keep `ENABLE_BACKGROUND_PROCESSING=false` and `ENABLE_EMBEDDING_REFRESH=false`.
  Background reactivation is a separate explicit decision. The acceptable
  operating ceiling and refresh cadence remain unset; fixed endpoint/secret/
  database storage costs remain.

## Local evidence and worktree ownership

- All four worktrees remain registered: this primary checkout, the cost worktree
  at `dist/worktrees/aws-cost-controls` on `codex/aws-cost-controls` / `d3f616e`,
  and the two sibling paths in the table. Do not remove the active cost worktree
  during dist cleanup. No new chat, subagent or worktree was launched here.
- Raw exports supplied on 2026-12-02 were moved with SHA-256 verification into
  ignored `dist/local-evidence/aws-cost-controls/2026-12-02/`:
  `output.txt` is now `cost-explorer-output.txt`; `output_secretscalls.txt` is now
  `secrets-manager-cloudtrail-sample.txt`. A local `manifest.json` records the
  original names/hashes. Keep these raw files local and uncommitted; do not upload
  them with planning documents or delete them during dist cleanup.
- Five primary-checkout handoff files blocked the post-merge pull because the
  incoming cost commit now tracks those paths. Their originals were preserved in
  `dist/pull-recovery-2026-12-07-060638/` before fast-forwarding local main.
  Planning edits were verified byte-for-byte unchanged by that update. Current
  cost handoffs/scripts are tracked; the two sibling `implementation-prompt.md`
  files remain local/untracked and belong in their respective feature PRs.
- Use only the `rmclimber` GitHub account. Repository-local credential username
  selects it; the PR helper verifies the authenticated login. A failed earlier
  PR API attempt selected `rmorrisai`; no PR was created with that account.

## Historical cost containment evidence — 2026-12-02

- User-returned state confirmed Source Dispatch DISABLED, embedding refresh
  DISABLED and both queue mappings Disabled. Aurora capacity stayed zero during
  the observed 06:39–06:57 Pacific interval. That is the latest direct cloud-state
  evidence, not a fresh post-deployment check. Queued messages retain their
  existing expiry policy; no purge or data deletion was authorized.
- Preserve the original runtime backup:
  `C:/Users/rm/AppData/Local/Temp/nrt-cost-pause-ccba683e6fa14b2b9f4bf8491e1b0edd`.
  User-reported Aurora settings were PostgreSQL 17.9, min 0 / max 1 ACU and
  300-second auto-pause. Do not raise minimum capacity or leave idle DB
  connections open to address resume behavior.
- November finalized unblended total was $75.60: Aurora compute $36.64,
  Secrets Manager requests $16.25, SQS requests $12.32 and endpoint hours $7.20.
  The user also reported a $138 forecast; no settled later bill or acceptable
  numerical budget has been established. Full exports remain at the ignored
  evidence paths above.
- All 30 sampled CloudTrail secret reads were successful Writer-role calls over
  eight seconds. This attributes that sample, not the whole monthly bill or
  successful downstream writes. Baseline code repeated feed sends and fetched
  credentials/opened a connection per delivery; retries could amplify volume.
  Local reductions in calls do not establish real dollar savings.
- Both operational scripts were syntax checked by Codex and run against AWS by
  the user in normal PowerShell. No AWS CLI was executed from Codex. The previous
  December 2 handoff/pending-implementation status is superseded by the current
  integration table above.

## Historical planning review — 2026-12-01

- Session-launch preference: the user will launch future implementation sessions
  to manage token budget; prepare handoffs without starting sessions unless
  explicitly instructed. See the decision log. Existing sessions are not canceled.
- Evidence: read the design documents, backlog, recommendation service and tests,
  Source Dispatch repository/handler and tests, ingestion infrastructure, and
  existing embedding retry implementation. Inspected local Git status, log,
  branches and registered worktrees; no remote fetch or runtime inspection.
- HEAD is `db6c7497f8e116287771229707ada989521aa29c` on `main`, dated
  2026-11-24. Stored `origin/main` points to the same commit; current remote
  state is unverified. The worktree was clean before this planning update.
  The primary checkout was the sole registered worktree at initial review;
  two implementation worktrees were subsequently requested by the user below.
- Compact/page-size controls are committed in `555ca6a`; synchronized top/bottom
  and numbered controls are committed and integrated in `db6c749`. Older notes
  describing these changes as local/uncommitted are superseded. Deployment and
  manual acceptance of those follow-ups remain unverified.
- No tests were run in this planning review. Earlier test results below are
  historical evidence, not a fresh verification of HEAD.

### Parallel implementation slices

User approved both slices and separate implementation sessions on 2026-12-01.
Worktrees were created from `db6c749`; both chats were confirmed active at startup,
with in-progress turns and completed initial worktree/document inspection commands.
Neither depends on semantic runtime recovery or requires a new dependency,
schema, or service in the authorized scope.

| Implementation chat | Worktree | Startup evidence (2026-12-01) |
| --- | --- | --- |
| `01a231da-a810-7102-ab32-e4bdb8c24cc5` (time explanations) | `C:/Users/rm/.codex/worktrees/52c2/next_right_thing` | `wait_threads`: active/inProgress; implementer began worktree/design review and spec/test planning. |
| `01a231da-b7b7-7821-af8e-f85d37863c67` (dispatch resume) | `C:/Users/rm/.codex/worktrees/ab7e/next_right_thing` | `wait_threads`: active/inProgress; implementer began worktree/design review and retry-budget planning. |

Both app-managed worktrees initially have detached HEAD at the baseline; no
feature commit or integration is claimed. The primary checkout remains on main.

| Slice | Boundary and ownership | Completion evidence |
| --- | --- | --- |
| Truthful recommendation time explanations | Recommendation service reason generation and its service/semantic tests; feature spec/test plan and explanation documentation. State resolved estimated duration and available time; say an item fits only when it does. Goal-attribution/ranking changes remain separately scoped. | Fitting, exact-boundary, slightly over-window and substantially over-window examples; known podcast duration and unknown-duration fallback; baseline, shadow, semantic and fallback paths. Winner, score, eligibility and historical event text retain their behavior. |
| Source Dispatch Aurora resume handling | Source Dispatch repository/handler and their tests; ingestion operational documentation and a focused feature spec/test plan. Bound retries of the source read before SQS sends, preserving visible failure after exhaustion. | Resume then success dispatches the expected jobs; exhaustion and non-retryable errors send no jobs and fail visibly; deadline/budget behavior is deterministic; existing source filtering, job contract and SQS failure behavior hold. |

- Local handoffs: `docs/features/recommendation-time-explanations/implementation-prompt.md`
  and `docs/features/source-dispatch-resume/implementation-prompt.md`. These are
  not yet tracked on main; their respective feature PRs should include them.
  Sessions own feature-local specs, test plans, implementation and reports.
  Routine wording and bounded retry policy choices are delegated in the prompts;
  significant architecture/product changes still require approval.
- Dispatch currently has a 60-second Lambda timeout; account for SDK timeouts/retries and
  leave time for SQS sends. The dispatch owner may make a narrowly justified
  existing-function timeout/configuration adjustment and focused infrastructure
  tests if needed, documenting the budget. Do not copy the embedding worker's five-minute
  execution budget or import its recommendation-specific adapter into dispatch.
  Review the existing retry pattern before deciding whether any extraction is
  justified; avoid shared refactoring as part of these independent slices.
- Coordination: one owner per slice; planning status, decision log and backlog
  stay with the planning owner. Slice owners update their own feature documents.
  Implementation can run in parallel, while integration and release are ordered
  because the deployment workflow is shared. No commits or releases are authorized.
- Uncertainty: the dispatch failure was historically user-reported; today's
  runtime reproduction is unverified. Local regression coverage will not by
  itself establish Aurora recovery or queue delivery in AWS.

## Prior implementation and validation evidence

### Strategic assessment — 2026-12-01

Planning assessment at baseline `db6c749`, based on repository/previous
user-reported evidence above; no new runtime or personal-use study performed.
The core ingestion-to-recommendation-to-disposition loop is implemented and
integrated. Regular usefulness and operational acceptance remain unproven.
The roadmap's personal-use phase should now drive prioritization.

Proposed initiatives for discussion, not an approved roadmap or implementation
authorization: (1) dependable, relevant next choices, including acceptance,
Goal intent, duration and real recommendation evaluation; (2) effortless daily
consumption and return, including device handoff and bookmarks; (3) feedback
that improves future choices, with explicit worthwhile/not-useful evidence
before automatic adaptation; (4) guided professional growth, with small
Goal-oriented sequences and progress evidence before broad integrations.
Favor a short personal-use trial and explicit usefulness/choice-friction
observations over adding more infrastructure or content types by default.

### Historical evidence

- Prior implementation evidence (2026-11-24): `555ca6a` contains
  the compact controls/page-size follow-up. Its deployment is not independently verified.
  Duplicated synchronized controls and numbered visited/next-page links are now
  included in this publication, following the user's cursor-API selection.
  Numbered jumps reuse saved positions; current-page highlighting appears only
  after success. Changed/final boundaries invalidate downstream history.
  This supersedes the older local/uncommitted status of that earlier follow-up below.
- Publication authorized by the user on 2026-11-24: commit and push the pagination
  UI changes and updated planning documents directly to main. Deployment of these
  new changes remains unverified; no manual deployment operation was requested.
- Placement-only checks passed 42 web tests, TypeScript and static build.
  Combined placement/numbered-navigation checks passed all 45 web tests in six
  files, TypeScript, static build with test public configuration and whitespace
  checks; details are in the implementation report. No live-browser or new
  database acceptance is claimed.
- Primary checkout: `C:/data/rick/projects/next_right_thing`, branch `main`.
  Before publication HEAD and stored `origin/main` were at `555ca6a`; original pagination integrated as
  `2498a3ef42d6442ea59fff43afaa67b4e641f390`.
  This was the sole registered worktree after cleanup on 2026-11-24.
- Pagination is **committed and integrated** as `2498a3e` (original feature
  commit `e877d77`). The user reported the PR merged/pulled on 2026-11-23
  and deployment completed on 2026-11-24. No independent deployment-run or
  authenticated live-browser verification is claimed.
- Content Items listing uses bounded server-side keyset pagination, default 50,
  collection-wide All/Snoozed/Completed/Archived filters, current-data semantics,
  cursor navigation and honest page counts. No schema migration was needed.
- Follow-up authorized on 2026-11-24 directly on main: compact chevron buttons
  with accessible labels and a 10/25/50/100 page-size selector (default 50).
  Changing size restarts page one, retains the filter and clears cursor history.
  That follow-up is committed as `555ca6a`; its deployment is unverified. The
  top/bottom and numbered-navigation follow-up is committed as `db6c749`.
- Existing capabilities: Cognito sign-in; Goals and lifecycle; RSS Content Sources
  and fetch health; article/podcast ingestion; recommendations for 1–240 minutes;
  Complete, 24-hour Snooze, Archive, history, provenance, diversity and themes.
- Recommendation eligibility is independent of browsing pagination. Its latest-50
  eligible-item pool, active Goals and recency/relevance/duration weights
  0.40/0.35/0.25 remain unchanged. Known duration wins over the summary estimate.
  **Duration remains soft scoring, not a hard eligibility filter.**
- Architecture remains static Next.js/S3/CloudFront, Cognito/API Gateway/Python
  Lambdas, private Aurora/psycopg/Alembic, and scheduled RSS ingestion. Semantic
  cache refresh uses the existing non-VPC Data API/Bedrock path. See
  [architecture](../architecture.md).

## Historical deployment and validation — through 2026-11-24

The current integration table and December 3 PostgreSQL validation supersede
older local/uncommitted statuses and PostgreSQL skips in this section. Live
acceptance gaps remain unless explicitly closed above.

- Pagination: deployed per user on 2026-11-24; real PostgreSQL integration and
  the full manual acceptance pass remain outstanding. Deployment alone does not
  establish those checks passed. Exact deployed SHA/environment was not independently
  inspected; `2498a3e` is the locally observed integrated commit.
- Original pagination verification recorded 2026-11-20: backend 241 tests run,
  OK with seven PostgreSQL skips; web 39 tests across six files passed;
  TypeScript, static build with test placeholders and whitespace checks passed.
  See the [implementation report](../features/content-items-pagination/implementation-report.md).
  Follow-up checks on 2026-11-24: web 41 tests/six files, TypeScript, static build
  with public test placeholders and whitespace checks passed. Backend tests were
  not rerun for the frontend-only follow-up; no new DB/manual acceptance is claimed.
- Semantic relevance: deployed but nonoperational due to AWS throttling per user
  on 2026-11-20; current runtime recovery, ranking mode and cache health remain
  unverified. Do not infer recovery from pagination deployment.
- Embedding concurrency fix: patch integrated as `351d01b`, equivalent to original
  `ee4d08e`. Its inclusion in repository history does not independently establish
  its runtime outcome.
- Podcast `f0280b5`: deployment, Healthy source status and an episode recommendation
  were user-reported. External playback, all dispositions and repeat-ingestion
  acceptance remain incomplete. Retain the data-science episode/Mandarin Goal
  mismatch as a relevance evaluation case.
- Historical 2026-11-19 public checks found podcast UI assets and parsed 1,046
  episodes from the provided feed. They did not inspect authenticated database rows.
  Historical Source Dispatch `DatabaseResumingException` handling remains a
  separate reliability follow-up.
- The shared workflow deploys ingestion before API/frontend. No workflow bypass,
  AWS CLI call, production migration or deployment was performed in this session.

## Worktree and branch cleanup — 2026-11-24

User authorized restoration and cleanup after moving the primary checkout onto
main. Evidence: `git status`, `git worktree list`, branch refs, bundle verification
and per-branch `git cherry origin/main` checks.

- Restored AGENTS.md, README.md, docs/features/backlog.md and both docs/planning
  files from the preserved planning stash; verified their stashed blob hashes
  before this requested update. Current integrated pagination feature docs were
  preserved instead of restoring the older stashed handoff versions.
- Archived five complete directories, including ignored local files and the
  pagination worktree's uncommitted AGENTS.md, then unregistered them:
  content-items-pagination, frontend-action-compatibility, nrt-main-integration,
  nrt-podcast and nrt-semantic. No secondary active worktree remains.
- Deleted 28 obsolete local branch names after preserving their tips in a verified
  complete Git bundle and checking no unmatched non-merge patches. Squash-merged
  equivalents were handled explicitly. No remote branches were deleted.
- Remaining local branches: `main`, `backup/main-before-cleanup-2026-11-24` at
  `f65933c`, and `content/multiple_types` at `1930062`. The latter has two
  unmatched patches and is retained for review. Do not bulk-delete it.
- Recovery material is local and ignored under
  `dist/git-cleanup-backup-2026-11-24/`: repository.bundle, original refs,
  removed-branch manifest, archived directories and RECOVERY.md instructions.
  Keep it before any dist cleanup. The original planning stash remains saved.
- At cleanup time planning/guidance and UI changes were uncommitted; publication
  subsequently included them in `db6c749`. The 2026-12-01 planning update was still
  uncommitted before this refresh. The user later authorized this December 7 planning
  documentation commit/PR; no merge or new deployment is authorized here.

## Current work and next actions

1. Complete post-deployment cost acceptance in normal PowerShell: both schedules
   and both mappings disabled, existing API behavior usable, sustained recent idle
   Aurora capacity zero. Use the [implementation report's commands](../features/aws-cost-controls/implementation-report.md).
   Do not reactivate work or infer savings from the successful workflow alone.
2. Refresh the two pending slices against integrated costs (`2dd8170` or the
   chosen later base) under separate ownership/authorization. Preserve pause
   controls plus Dispatch's 240-second timeout; retain explanation fallback and
   API-example coverage. Rerun affected checks when inputs change. The earlier
   combined-copy validation is evidence, not an integration of those slices.
3. Complete live pagination acceptance on a large collection, including both
   synchronized controls, page size, filters, final/empty pages, retries and
   current-data behavior. Real PostgreSQL pagination tests passed December 3;
   device/browser and production query-performance acceptance remain separate.
4. Continue separately scoped semantic operational/relevance acceptance and
   capture exact texts/mode for the reported cross-Goal mismatch. The local
   semantic cache tests passed; Bedrock availability and real quality/cost remain
   unverified. Keep Goal attribution distinct from the pending time-text fix.
5. Review `content/multiple_types` unmatched patches before future cleanup.
   Preserve recovery archives, raw local evidence, active worktrees and the stash.
6. Future candidates remain in the [single backlog](../features/backlog.md).
   This documentation PR does not authorize new features, sibling commits,
   reactivation, a merge or a deployment.

Open uncertainty: current cloud pause/API acceptance, actual post-change billing,
operating ceiling/refresh cadence, live device usefulness, semantic runtime and
quality, production query performance and the retained unmatched patches.
