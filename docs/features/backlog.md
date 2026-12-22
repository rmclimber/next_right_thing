# Feature Backlog

Updated 2026-12-07, America/Los_Angeles; integration baseline `2dd8170`.
Current evidence and release boundaries are in [project status](../planning/PROJECT_STATUS.md).

## Next

### P0 — AWS cost controls: live acceptance and budget

- Implemented/integrated: [PR #40](https://github.com/rmclimber/next_right_thing/pull/40)
  merged on 2026-12-07 as `2dd8170` (feature commit `d3f616e`). Default-false
  background/embedding controls, bounded credential cache, Writer batch reuse and
  pre-publication duplicate suppression are on main. The implementation handoff
  is complete; do not reopen these as unimplemented tasks.
- Deployment: the [automatic development workflow](https://github.com/rmclimber/next_right_thing/actions/runs/47837349400)
  succeeded, including ingestion/API deployment; production was skipped. This
  refresh performs no deployment. Live states and actual savings need acceptance.
- Local validation complete: PostgreSQL 17.12 cost-only 275, costs+Dispatch 298,
  all-three 303 passed, zero skips; cfn-lint passed for every copy. The test DB
  was isolated/removed and the app DB unused. See [validation evidence](aws-cost-controls/postgresql-validation-2026-12-03.md).
- Remaining: independently verify both schedules and both mappings disabled after
  deployment, existing API behavior and sustained zero idle Aurora capacity.
  Compare daily actual requests/costs after billing settles. Keep both background
  controls false; agree an operating ceiling and refresh cadence before any
  separately approved reactivation. Fixed endpoint/storage costs remain.
- User's original concern: $75.60 November bill and $138 forecast were unacceptable.
  The verified zero-capacity pause was observed December 2, not a fresh current
  measurement. No measured dollar savings or forecast resolution is claimed.
- [Specification](aws-cost-controls/spec.md), [test plan](aws-cost-controls/test-plan.md),
  [compatibility review](aws-cost-controls/compatibility-review-2026-12-03.md).
  Source Dispatch/time explanations remain separate pending slices below; their
  compatibility copies were tested but their code was not integrated by costs.

### P0 — Close podcast and semantic track acceptance

- Status: review/validation pending; see [project status](../planning/PROJECT_STATUS.md).
- Update (2026-11-20): semantic slice is deployed but not operational due to AWS
  throttling, per user. Do not troubleshoot it in the pagination session. Closing
  its operational acceptance is not a prerequisite for pagination implementation.
- Historical progress (2026-11-19): user confirms podcast feed now shows Healthy and reports
  an episode recommendation; full playback/disposition/idempotency acceptance
  remains incomplete. Semantic work is committed as `63ddedf` on
  `codex/semantic-relevance` at that time. Semantic work is now integrated on main
  as `aef6c55`; runtime recovery and full acceptance remain unverified.
- Objective/value: complete discovery/relevance acceptance while independent,
  bounded work such as pagination can proceed in parallel.
- Scope: review the complete semantic diff, PostgreSQL integration, combined
  regression checks, podcast manual acceptance, real semantic evaluation and
  separately approved integration/deployment. No new ranking architecture.
- Dependencies: local PostgreSQL coverage passed December 3; retain it when code
  changes. Coordinate ownership and obtain separate release/model-access approval
  for live checks.
- Observed runtime issue (2026-11-19): user-run Source Dispatch failed before
  queuing jobs with `DatabaseResumingException`. Retry after Aurora wakes for
  immediate diagnosis; propose bounded resume handling and a regression test
  before declaring cold-start dispatch reliable. The separately approved local
  resume implementation is now pending refresh/PR as described below.
- Acceptance: exact reviewed commits and test results recorded; podcast release
  and manual status explicit; baseline fallback/soft duration preserved; real
  labeled evaluation informs a separate shadow/semantic activation decision.
- Parallelism: fixture/label preparation and podcast acceptance can run alongside
  semantic review, with one owner for implementation and shared planning files.

### Content Items pagination — merged and deployed; acceptance pending

- Integrated as `2498a3e` on main (original feature commit `e877d77`).
  PR merge/pull user-reported 2026-11-23; deployment user-reported 2026-11-24.
- Implemented: server-side cursor pagination, default 50, collection-wide
  disposition filters, Next/Previous, bounded queries and honest page counts.
  Recommendation candidate selection and soft duration eligibility are unchanged.
- 2026-11-24 follow-up authorized directly on main: compact accessible chevrons and
  10/25/50/100 items per page (default 50); size changes restart page one with the
  current filter. That follow-up is committed as `555ca6a`; deployment unverified.
- Additional user-selected follow-up: matching controls above/below the list and
  numbered links to visited pages plus the next cursor-backed page. Numbered
  jumps reuse known positions, without a total count or backend extension.
  Committed/integrated as `db6c749`, confirmed 2026-12-01; deployment remains unverified.
  Follow-up results are in the report.
- Verification: original backend 241 tests, seven PostgreSQL skips; web 39 tests,
  TypeScript and static build passed. Real PostgreSQL pagination/ownership
  tests passed with zero skips in the December 3 cost compatibility runs; full
  manual/device acceptance remains outstanding; see [report](content-items-pagination/implementation-report.md)
  for follow-up results and [test plan](content-items-pagination/test-plan.md).
- The feature worktree was archived/unregistered and its local branch deleted
  during authorized 2026-11-24 cleanup. Four worktrees are now registered; see
  project status. Recovery details and the two unmatched patches retained on
  `content/multiple_types`
  are recorded in [project status](../planning/PROJECT_STATUS.md).
- [Specification](content-items-pagination/spec.md); the original
  [implementation prompt](content-items-pagination/implementation-prompt.md)
  is historical handoff context, not current worktree/setup instructions.

### P1 — Trustworthy recommendation explanations

- Status: time-explanation subset implemented locally and uncommitted in its
  December 1 worktree; refresh/PR and release remain separately authorized. The
  all-three compatibility copy passed 303 tests with zero skips. Goal attribution
  remains a separate proposal; this fix does not change ranking.
- Objective/value: let users trust claims about time fit and Goal relevance.
- Scope: correct baseline explanations that currently say an over-window item
  “fits”; show actual estimated/available time using existing response fields.
  Preserve eligibility, scores, tie-breaking and historical event text.
- Goal attribution investigation: user reports a data-science episode attributed
  to their Mandarin-learning Goal despite ML-interview/Bayesian-statistics Goals.
  Exact Goal/episode wording and deployed ranking mode have not been captured.
  Lexical matching counts generic words such as `learn`, a plausible false-match
  cause, not a confirmed diagnosis. Semantic mode chooses maximum similarity
  without a calibrated attribution threshold and remains opt-in/fallback-capable;
  PR merge alone does not establish this example is fixed.
- Dependencies: refresh the existing implementation against integrated costs,
  retain recommendation/semantic fallback tests and include the owner's
  `docs/api-contracts.md` example follow-up in its PR. No live embeddings are
  required for the time-text subset. Reproducing and correcting Goal attribution
  is a separate follow-up, not part of that subset.
- Acceptance: fitting, slightly over-window and substantially over-window items
  get truthful new explanations; over-window items can still win; known/unknown
  duration and legacy actions retain their behavior; deterministic tests cover
  the changed user-visible text and unchanged selection.
- Additional acceptance: reproduce the reported cross-Goal mismatch with frozen
  texts and evaluate baseline/shadow/semantic outcomes. Do not confidently name
  an unrelated Goal on weak evidence. Agree evidence/wording policy in the spec;
  any ranking correction is explicit, separately scoped and regression-tested.

### P1 — Source Dispatch Aurora resume handling

- Status: implemented locally and uncommitted in its December 1 worktree. The
  costs+Dispatch copy passed 298 tests with zero skips and cfn-lint; refresh/PR
  and release remain separately authorized.
- Objective/value: avoid losing a dispatch attempt solely because Aurora is
  resuming, while keeping terminal failures visible.
- Evidence: historical user-reported `DatabaseResumingException` before any
  jobs were queued; current dispatch repository makes one explicit Data API
  call without resume handling. A live reproduction has not been obtained.
- Scope: bounded retry of the source read before SQS sends, preserving active
  RSS filtering, ownership/job contract and existing SQS failure behavior.
  Use the existing Data API architecture; no new queue, schedule or dependency.
- Implemented local policy: at most three reads for DatabaseResumingException,
  5/10-second waits, explicit SDK timeouts and a dispatch reserve; intended
  function timeout 240 seconds. Cost-only main still has 60 seconds. Refresh the
  template by retaining both the 240-second budget and all pause conditions.
  Preserve separate ownership; do not couple Dispatch to recommendation code.
- Acceptance: resume then success sends expected jobs; exhaustion/permanent
  failure sends none and surfaces failure; deadline handling is bounded; warm
  success, empty source list and SQS failure retain their behavior. Add behavioral
  regression coverage, then separately verify recovery/delivery after an approved
  release. Preserve existing duplicate-delivery/idempotent ingestion semantics;
  do not claim exactly-once dispatch.
- Parallelism: own `backend/nrt_backend/lambdas/source_dispatch/`, its two test
  modules and focused feature/ingestion docs. Coordinate infrastructure changes
  if the budget cannot fit; keep shared planning/deployment edits with one owner.

## Soon

### Recommendation continuity, Goal priority and recurring activities

- Status: ideas requested by the user on 2026-12-18; design and prioritization
  remain open. These are separate candidate features, not implementation approval.
- **In-progress Content Items:** let a user flag an item as in progress so it can
  be recommended again immediately when enough time is available. Define how
  this interacts with existing dispositions, repeat suppression and time fit.
- **Goal priority:** let a user prioritize Goals so activities supporting a
  higher-priority Goal are more likely to be recommended. Define priority controls,
  how Goal relevance is established, and its effect on ranking and explanations;
  consider the manual associations proposal below.
- **Recurring activities:** support an activity such as “Do Math Problem” that
  is usually recommended first when enough time is available, so a user can
  chip away at a large project or skill. Define recurrence, time fit, how it
  competes with other recommendations and its relationship to Actions and Goals.
- Resolve these product and domain questions before implementation; preserve
  truthful explanations and immutable Recommendation Event history. Review any
  architectural changes and record an ADR as required.

### P2 — Manual Goal associations for Content Sources and Content Items

- Status: proposed from user feedback on 2026-11-19; design required.
- Objective/value: express why a feed or episode is useful without depending
  entirely on lexical overlap or embeddings.
- Proposed starting point: let a user associate a Content Source with one or
  more of their Goals; consider per-Content Item assignments/overrides as a
  follow-up or part of the smallest coherent flow. Support articles as well as
  podcasts. Keep deterministic manual intent distinct from inferred similarity.
- Decisions before implementation: source inheritance versus item override/
  exclusion, multiple Goals, effects on ranking/explanations versus eligibility,
  and treatment of paused/completed/archived Goals. Do not implicitly turn an
  association into a hard eligibility filter or replace semantic evaluation.
- Dependencies: the domain currently defers persisted Content Item/Goal
  relationships; propose the domain/data/API changes and ADR for architectural
  consequences, obtain required approval, and coordinate recommendation-service
  ownership after semantic integration. Avoid introducing a Topic framework just
  to support explicit user associations.
- Acceptance: users can assign/remove only their own Goals; future attribution
  reflects the agreed source/item precedence; manual evidence is identified
  accurately; edits affect future decisions without rewriting history; inactive
  Goals, multiple assignments and cross-user access have deterministic coverage.

### P2 — Better article-duration estimates

- Status: proposed; already identified in [roadmap](../roadmap.md).
- Objective/value: make short-session recommendations reflect article length
  more accurately when feeds include full content.
- Scope: define reliable full-entry evidence and derived word count; retain a
  conservative excerpt-only fallback. Evolve existing ingestion and duration
  resolution; do not write estimates into known `duration_minutes`.
- Dependencies: agree evidence/fallback semantics in a feature spec; review any
  additive migration/API changes and podcast interaction before implementation.
- Acceptance: full-content, excerpt-only, missing/HTML content, and duplicate
  ingestion cases behave deterministically; known podcast duration wins;
  estimates remain distinct from source-provided duration; soft eligibility and
  article/podcast controls remain intact. Final numeric policy requires design.

### P3 — Cross-device handoff for episodes and articles

- Status: backlogged from user feedback on 2026-11-19; discovery/design first,
  not a commitment to native push or a new integration.
- Objective/value: move a recommended episode from desktop NRT to Apple Podcasts
  on an iPhone without manually searching; later open an article on an iPad.
- Scope candidates: copy/share links or QR handoff as a small first step;
  investigate exact-episode Apple Podcasts links and their required identifiers
  before selecting a mechanism. Sharing an audio enclosure URL alone does not
  establish that Apple Podcasts will open the matching catalog episode.
- Dependencies/questions: current podcast `url` is the audio enclosure; the
  original episode permalink/catalog identifiers are not separately persisted.
  Determine discoverable identifiers and device/browser behavior before proposing
  metadata/API changes. Confirm whether a phone opening NRT itself meets the need
  or whether direct Apple Podcasts handoff is essential. Defer account pairing,
  notifications/native apps and external sending until justified and authorized.
- Acceptance: the chosen handoff reaches the same episode on the destination
  device with a useful fallback when app linking fails; a portable article path
  is documented; no user token/private context is embedded in public handoff URLs;
  sharing/opening does not mark the item Complete. Verify on the user's actual
  desktop/iPhone/Apple Podcasts setup rather than assuming deep-link support.

### P3 — Bookmark Content Items

- Status: proposed; already identified in [roadmap](../roadmap.md).
- Objective/value: return to useful material encountered during a short session.
- Scope: smallest save/unsave and saved-items return path through existing Item
  APIs/UI. Define its relationship to dispositions before adding persistence.
- Dependencies: product decision on whether bookmarks affect eligibility;
  approved spec/data/API contract. Do not invent a new disposition implicitly.
- Acceptance: users save, find and unsave owned articles/episodes; other users
  cannot access them; repeated saves are safe; Complete/Snooze/Archive and
  recommendation behavior follow the agreed contract with regression coverage.
- Parallelism: design can accompany duration evaluation; simultaneous coding
  requires distinct ownership of shared Item repository/API/UI/migration files.

## Later / Ideas
- randomly select among older ideas
- support addition of research articles, books, book chapters
- support longer-term roadmaps
