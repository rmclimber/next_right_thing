# Planning decision log

## Writer live acceptance outcome — 2026-12-22

- User reports the deployed Writer successfully inserted one controlled message
  after an idle database check, with the queue empty and all four triggers
  disabled afterward. Item and source were archived and Aurora returned to zero.
  Full evidence and limits are in [project status](PROJECT_STATUS.md).
- The $1 ceiling is a planning target; settled test-window cost is not yet known.
  First-delivery success does not establish automatic SQS redelivery. Any fault
  injection or standing background activation remains a separate decision.

## Writer live acceptance preparation — 2026-12-16

- User requested a bounded live acceptance plan. The
  [runbook](../features/writer-cold-start/live-acceptance.md) requires a separately
  approved development release and test window, a confirmed empty queue, one
  dedicated message, a time-limited Writer mapping and verified shutdown.
- A first-delivery success cannot prove automatic redelivery. Fault injection
  is deferred to a separately designed and approved isolated test; an operator
  must choose a numerical spend ceiling before the live window.

## Writer cold database handling — 2026-12-16

- User authorized implementation after reviewing the proposed slice. The local
  implementation and timing limitations are in
  [ADR-0011](../adr/adr-0011-writer-cold-database-budget.md). It supersedes
  ADR-0010's Writer connection timeout; background activation and deployment
  remain separate decisions. Full backend tests passed with eight DB skips.

## Controlled ingestion acceptance preparation — 2026-12-09

- User reports all four triggers disabled and Aurora returning to zero after
  normal app use; daily billing reduction supports containment. See project status.
- User requested preparation of exact acceptance commands, not cloud execution.
  The [runbook](../features/aws-cost-controls/controlled-ingestion-acceptance.md)
  keeps schedules/mappings disabled and manually steps one fixture through Fetch,
  the existing normalized queue and Writer. It excludes Dispatch and automatic
  event-source delivery; it does not authorize standing background activation.
- Existing count logs suffice for duplicate/persistence acceptance. Secret reads
  can be corroborated through Writer-role CloudTrail events; connection opens
  are not exposed by current summaries and must not be claimed as measured.
- Baseline `754250e`; runbook unexecuted. No architecture/runtime change,
  dependency, commit, push or deployment is part of this preparation.

## Cost-first integration and evidence custody — 2026-12-07

- Status: **Cost controls integrated; planning-only commit/PR authorized.** The
  user chose costs first, authorized commit/PR creation, and subsequently merged
  [PR #40](https://github.com/rmclimber/next_right_thing/pull/40) by rebase as
  `2dd8170` on main (original feature commit `d3f616e`). Local main was safely
  fast-forwarded after preserving five blocking untracked handoff files.
- Evidence: GitHub PR metadata and the [development workflow/job results](https://github.com/rmclimber/next_right_thing/actions/runs/47837349400)
  were read as `rmclimber` on 2026-12-07. Development migration, ingestion and API
  deployment steps succeeded; production was skipped. No deployment was triggered
  by this documentation work. Post-deployment live trigger/API/idle acceptance and
  actual savings remain unverified.
- Validation: on a disposable localhost-only PostgreSQL 17.12 database, cost-only
  275 tests, costs+Dispatch 298 and all three slices 303 passed with zero skips;
  all three templates passed cfn-lint. Database removed, app DB unused. This closes
  the old PostgreSQL test gap, not AWS operational acceptance. See
  [the validation report](../features/aws-cost-controls/postgresql-validation-2026-12-03.md).
- Decision: keep background and embedding controls false until separately approved
  reactivation. Dispatch and time-explanation implementations remain local and
  uncommitted; refresh them against costs and rerun checks when inputs change.
  Preserve Dispatch's intended 240-second timeout alongside all pause conditions.
- Evidence custody: keep the raw billing and CloudTrail exports uncommitted in
  ignored `dist/local-evidence/aws-cost-controls/2026-12-02/`, with original names
  and SHA-256 hashes in its local manifest. Do not upload raw exports or remove
  them during cleanup. Version the summaries in planning documents. Keep the
  sibling prompts with their future feature PRs and old handoff copies archived.
- Account preference: use only `rmclimber` for repository authentication. A
  previous failed PR API request used `rmorrisai`; the successful PR was created
  as `rmclimber`, and the repository credential username now selects that account.
- This refresh preserves earlier planning decisions, records their superseding
  outcomes, and changes only PROJECT_STATUS, this log and the backlog. Commit/push
  the documentation branch and open its PR; do not merge or deploy. No new
  implementation session, subagent or feature work is authorized.

## Cost-fix handoff and pending-slice coordination — 2026-12-02

Historical handoff; cost implementation/integration and local PostgreSQL gaps are
superseded by the December 7 entry above. Sibling ownership boundaries remain.

- Status: user requested a separate cost worktree and implementation prompt;
  user will launch the implementation session. Created `codex/aws-cost-controls`
  at `db6c749`, with seeded spec/test plan/prompt and operational scripts.
- Prioritize deployment-persistent pause, credential/connection overhead and
  repeated feed work. Keep existing services and deterministic domain identity;
  significant architecture changes still need an ADR and approval.
- User explicitly confirms neither December 1 slice deployed. Git status and
  reports show both local/uncommitted. Source Dispatch overlaps ingestion
  template/docs/tests; refresh and preserve cost controls plus intended timeout
  before either PR. Explanations require combined regressions after shared
  database-helper changes. No sibling edits or automatic merging is authorized.
- No commit, PR, release or implementation-session launch was performed. Scope,
  ownership, evidence and pre-PR checklist are in the
  [handoff](../features/aws-cost-controls/implementation-prompt.md).

## Operating-cost constraint — 2026-12-02

- Containment outcome: the user ran the prepared pause script and returned all
  four components disabled plus a sustained zero-Aurora-capacity interval.
  Treat live background work as intentionally paused. Preserve the original
  settings backup recorded in project status. Reconcile infrastructure before
  deployment; do not silently restore schedules/consumers during other work.

- Status: **Accepted constraint**, explicit user report that approximately
  $75/month and a $138 forecast are unacceptable. Numerical budget is pending.
- Cost containment takes priority over roadmap expansion. Investigate actual
  usage types before promising savings or choosing a database replacement.
  Repeated duplicate feed processing is a confirmed code path; its contribution
  to the bill is not yet verified. Preserve data and required connectivity.
- No AWS CLI execution from Codex, infrastructure deployment, or implementation
  session launch is authorized by this investigation. Read-only local review and
  exact user-run billing commands are the current work.

## Implementation session launch control — 2026-12-01

- Status: **Accepted**, explicit user preference after the initial two launches.
- Prepare worktrees and implementation prompts when requested, but leave
  launching implementation sessions to the user. Do not infer launch permission
  from selecting a slice or asking for parallel-work preparation. Any future
  agent-launched implementation session requires explicit user instruction.
- Rationale: the user controls concurrency and token budget. This preference
  does not request cancellation of the two sessions already started.

## Parallel implementation authorization — 2026-12-01

- Status: **Approved for implementation in separate worktrees/sessions** by
  explicit user instruction on 2026-12-01. No commit, merge, push or deployment
  approval is inferred. The primary chat continues planning/progress discussion.
- Recommend pairing truthful recommendation time explanations with bounded
  Source Dispatch Aurora resume handling. Baseline `_reason` unconditionally
  claims time fit; dispatch performs its Data API read without explicit resume
  handling. The latter's live failure is historical, not newly reproduced.
- Keep Goal attribution/ranking correction separate from the time-text slice.
  Keep dispatch retries before SQS sends and within a deliberate execution
  budget; do not broaden this into semantic refresh or shared retry architecture.
- Separate recommendation-service and Source Dispatch file ownership allows
  parallel implementation after selection/specification. One planning owner
  maintains shared planning files; shared-workflow releases remain coordinated.
- Baseline: clean `main` at `db6c749`; one registered worktree. Pagination UI
  follow-ups are committed/integrated; their deployed/manual status is unverified.
- Evidence, acceptance checks and unresolved wording/budget choices are in
  [project status](PROJECT_STATUS.md#parallel-implementation-slices) and the
  [backlog](../features/backlog.md). Initial review did not implement features;
  the subsequent handoff wrote two implementation prompts and requested two
  app-managed worktree chats. Startup evidence is tracked in project status.
- Delegate routine explanation wording and bounded dispatch retry policy to the
  respective implementers. Dispatch alone owns any narrowly required existing
  function timeout adjustment and focused infrastructure checks; new resources
  or significant architectural changes still need approval and an ADR.

## Pagination control placement follow-up — 2026-11-24

- User requested matching pagination widgets at the top and bottom of the display
  plus numbered Go To Page controls. Top/bottom placement uses the existing shared
  page/filter/size state; both navigation regions have distinct accessible labels.
- User selected visited pages plus the next available page using existing cursors.
  Both bars show numbered buttons with the current successful page highlighted.
  Direct numbered jumps use saved cursors; unchanged boundaries retain later
  positions, changed/final boundaries invalidate downstream history. Filter/size
  changes reset history; failed/stale responses do not advance it.
- No total count, unknown-page jump, backend change or snapshot is introduced.
- Local baseline `555ca6a` contains the earlier compact controls/page-size change.
  The user subsequently authorized committing and pushing the placement/numbered
  navigation changes and planning documents directly to main on 2026-11-24.
  Deployment outcome remains unverified; no manual deployment is requested.

Recorded 2026-11-19; updated 2026-11-24. Dates below distinguish recording from an original
decision date when known. This log indexes constraints; substantial architecture
decisions remain in [ADRs](../adr/). Entries do not authorize deployments.

## Soft duration eligibility

- Date: recorded 2026-11-19; original acceptance date unknown.
- Status: **Accepted**; explicitly reported accepted in the user's planning
  handoff and corroborated by domain/specification/code/tests.
- Decision: exceeding available time lowers duration-fit score but does not
  exclude a Content Item. Keep eligibility distinct from relevance and fit.
- Rationale: preserve sensible flexibility while using time as a ranking signal.
- Alternative: strict maximum-duration filtering; not the accepted behavior.
- Consequences: over-window items can win, including known-duration episodes;
  explanations must accurately state the actual duration. Changes need an
  explicit product decision and regression coverage.
- Evidence: [domain model](../domain-model.md),
  [podcast spec](../features/podcast-support/spec.md),
  [scoring](../../backend/nrt_backend/recommendations/scoring.py),
  [semantic test plan](../features/semantic-relevance/test-plan.md).

## Generic content and consumption contracts

- Date: recorded 2026-11-19; ADR-0007 has no explicit decision date.
- Status: **Accepted**, per ADR-0007 and committed implementation.
- Decision: evolve Content Item with independent item type and nullable known
  duration; retain ephemeral Candidate Actions and durable Recommendation Events.
  New actions use `consume_content_item`; historical `read_content_item` stays valid.
- Rationale/alternative: extend existing abstractions instead of separate
  per-medium entities or rewriting history.
- Consequences: RSS remains the source type for podcasts; preserve known versus
  estimated duration and schema/Writer/frontend rollout ordering.
- Details: [ADR-0007](../adr/adr-0007-generic-content-item-contract.md).

## Initial podcast boundaries

- Date: recorded 2026-11-19; committed as `f0280b5` on 2026-11-18.
- Status: **Accepted in committed specification**; live acceptance unverified.
- Decision: identify episodes by valid HTTP(S) audio enclosures; store enclosure
  in existing URL and description in summary; external listening only. Unknown
  duration keeps the common fallback. Duplicate discovery is insert-only.
- Rationale: deliver usable discovery through existing ingestion and UI contracts.
- Alternatives/deferred: player, playback state, transcription, directory search,
  new media/source fields, historical reclassification and a listening-time model.
- Consequences: historical articles stay unchanged; missing audio MIME metadata
  is not guessed. Existing fields also supply semantic input without transcription.
- Details: [podcast spec](../features/podcast-support/spec.md).

## Cached semantic reranking

- Date: recorded 2026-11-19; ADR-0008 original decision date unspecified.
- Status: **Accepted according to ADR-0008, now committed in `63ddedf`**. Prior approval
  is repository-reported, not newly granted or independently verified here.
- Decision: precompute versioned, text-hashed Titan V2/256-dimensional vectors;
  PostgreSQL JSONB caches, exact cosine in the existing bounded pool; baseline
  default, optional shadow/semantic; whole-pool fallback on incomplete coverage.
- Rationale/alternatives: bounded reranking needs no vector index or database;
  provider calls belong outside request handling. Keep eligibility/duration fixed.
- Consequences: additive migration and refresh required; real human evaluation
  precedes activation. Synthetic scores are not evidence of model quality.
- Details: [ADR-0008](../adr/adr-0008-semantic-relevance-cache.md),
  [design](../features/semantic-relevance/design.md),
  [evaluation procedure](../features/semantic-relevance/operations.md).

## Scheduled embedding refresh

- Date: 2026-11-18 approval **recorded in ADR-0009**; inspected 2026-11-19.
- Status: **Accepted according to ADR-0009, now committed in `63ddedf`**; implemented
  locally, not deployed per that record. No renewed architectural approval is
  inferred or required merely to preserve this status.
- Decision: dedicated non-VPC Lambda + Data API + Bedrock every two hours,
  bounded work/retries, shared caches. Application database paths stay unchanged.
- Rationale/alternatives: reuse existing Data API precedent; defer NAT/Bedrock
  endpoint, coordinator/private Lambda pair, and event-driven queue complexity.
- Consequences: separate infrastructure/release review; refresh can run while
  ranking remains baseline. Freshness depends on healthy sweeps and budgets;
  Aurora wake cost and regional model access need verification. The proposal
  originally enabled the schedule by default; integrated cost controls now make
  both background and embedding controls default false (ADR-0010).
- Details/cost scenarios: [ADR-0009](../adr/adr-0009-automatic-embedding-refresh-proposal.md).
  Cost figures there are historical proposal estimates, not current verified pricing.

## Planning continuity and release authority

- Date: 2026-11-19.
- Status: **Accepted**, explicit user planning handoff.
- Decision: use [PROJECT_STATUS.md](PROJECT_STATUS.md), this log, the existing
  [feature backlog](../features/backlog.md), feature specs/test plans and ADRs.
  Plan and coordinate; implement features only when instructed. Do not commit,
  merge, push or deploy without approval or alter another session's work.
- Rationale/alternative: a small repository memory system avoids duplicating
  project history or creating a second backlog.
- Consequences: record evidence and uncertainty, preserve ownership boundaries,
  and distinguish code, integration, release, and manual acceptance every session.

## Pagination can proceed independently of semantic runtime

- Date: 2026-11-20.
- Status: **Accepted for implementation handoff**, user requested prompt/worktree
  preparation after confirming semantic relevance is deployed but throttled.
- Decision: implement bounded Item API/UI pagination in its own worktree using
  existing Aurora ownership/state queries. Default 50, server filters and cursor
  navigation; no embedding/model calls or semantic troubleshooting in this slice.
- Rationale/alternative: the listing handler/repository have no semantic-service
  dependency. Waiting for runtime embeddings would unnecessarily block this work.
- Consequences: base `aef6c55` includes semantic code, which need not be operational
  for implementation/tests. The shared deploy workflow's ingestion-before-API
  sequence can still block release. Keep the embedding-fix branch separate and
  coordinate approved integration/release rather than modifying infra here.
- Details: [pagination spec](../features/content-items-pagination/spec.md),
  [handoff](../features/content-items-pagination/implementation-prompt.md).


## Pagination integration, cleanup and compact controls

- Date: 2026-11-24.
- Status: **Accepted by explicit user instruction**. Original pagination is
  integrated as `2498a3e` and deployed per user; the UI follow-up is authorized
  directly on main at that time. The follow-ups were later committed as `555ca6a`
  and `db6c749`; the earlier local/uncommitted status is superseded.
- Decision: replace large Next/Previous text buttons with compact chevron buttons,
  preserving accessible names, hover labels and loading/final-page disabling.
  Expose 10/25/50/100 items per page, default 50, through the existing API limit.
  Restart at page one and clear cursor history when size changes; retain the
  selected filter. Size is local page state and resets to 50 on reload.
- Rationale: meet the user's preference through the existing cursor/API/page
  abstractions. No backend, schema, dependency, recommendation or architecture
  change is required. This supersedes the original slice's no-size-picker boundary.
- Cleanup: restore planning files selectively, preserve current feature docs,
  archive all five obsolete worktree directories and a complete Git bundle,
  then unregister worktrees and remove 28 integrated/equivalent local branches.
  Keep the planning stash, backup branch and `content/multiple_types` with its
  two unmatched patches. Remote branches remain untouched.
- Consequences at cleanup time: main was the only active checkout; recovery
  material remains local
  in ignored `dist/git-cleanup-backup-2026-11-24/`. Neither deployment reports nor
  patch equivalence establish real DB/manual acceptance. No commit or push is
  authorized for the current documentation/UI update.
- Evidence: [project status](PROJECT_STATUS.md),
  [pagination specification](../features/content-items-pagination/spec.md) and
  [implementation report](../features/content-items-pagination/implementation-report.md).
