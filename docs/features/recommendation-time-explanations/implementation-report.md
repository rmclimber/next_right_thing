# Truthful recommendation time explanations implementation report

Historical December 1 report. The [December 8 refresh report](refresh-report-2026-12-08.md)
supersedes its old worktree/base and PostgreSQL skips, and includes the API
documentation follow-up. Release and live acceptance remain pending.

Date: 2026-12-01 (America/Los_Angeles).
Baseline: `db6c7497f8e116287771229707ada989521aa29c`.
Worktree: `C:/Users/rm/.codex/worktrees/52c2/next_right_thing`.

## Outcome and scope

Implemented and verified locally; all changes are uncommitted. Not committed or
integrated, deployed, or manually validated. No PR, migration, live cloud call,
AWS CLI command, dependency/environment installation, or shared-file edit was made.
The primary checkout and the other implementation worktree were left untouched.

Baseline reasons now state the resolved estimate and available time, claiming fit
only when the estimate is at or below the window. Longer estimates explicitly
exceed the window. Recency and Goal attribution remain. Successful semantic prose
is unchanged; shadow and semantic fallback receive corrected baseline reasons.

Sample reasons:

- `Recent item that fits your 10-minute window. Estimated duration: 5 minutes; available: 10 minutes.`
- `Recent item that matches your goal "Bayesian statistics" and fits your 10-minute window. Estimated duration: 10 minutes; available: 10 minutes.`
- `Recent item that exceeds your 10-minute window. Estimated duration: 11 minutes; available: 10 minutes.`
- `Recent item that matches your goal "Bayesian statistics" and exceeds your 10-minute window. Estimated duration: 40 minutes; available: 10 minutes.`
- `Recent item that exceeds your 1-minute window. Estimated duration: 5 minutes; available: 1 minutes.`
- `Recent item selected using similarity to your goal "Learn Bayesian statistics". Estimated duration: 40 minutes; available: 10 minutes.`

Only `_reason` changes in production code. Duration resolution, ranking/weights,
eligibility, candidate pool, diversity, tie-breaking and fallback are untouched.
Over-window episodes remain selectable. One new event receives the same reason
as the response; no event/history update path or schema changes were introduced.
No architecture/product ambiguity required approval or an ADR.

## Changed files

- `backend/nrt_backend/recommendations/service.py`: truthful baseline fit wording
  plus both time values; reuse the existing semantic time detail verbatim.
- `backend/tests/test_recommendations_service.py`: known podcast boundaries with
  matched/unmatched Goals and an older competitor, heuristic fallback for articles
  and episodes, old-content recency, fixed winner/duration/score and event reason.
- `backend/tests/test_semantic_relevance.py`: boundary matrices for shadow and
  missing-cache/read-failure fallback, successful semantic explanations with and
  without a matching Goal, and unknown duration at one minute available.
- `docs/features/recommendation-time-explanations/spec.md`: explanation policy,
  examples and preserved contracts.
- `docs/features/recommendation-time-explanations/test-plan.md`: Given/When/Then
  coverage, execution results and manual acceptance.
- `docs/features/recommendation-time-explanations/implementation-prompt.md`:
  unchanged canonical handoff copied from the primary checkout.
- `docs/features/recommendation-time-explanations/implementation-report.md`:
  this report.

## Verification

The assigned worktree started clean at the expected baseline (detached HEAD).
Read AGENTS.md, vision, domain model, architecture, engineering, recommendation
and API docs, podcast/semantic specs and test plans, current primary planning
context, candidates, scoring, repository and consumer code before implementation.
Created the focused spec/test plan before changing code.

Used the existing primary-root `.venv` read-only, without changing editable-package
registration or installed packages. Process-local PYTHONPATH was verified to load
`nrt_backend.__file__` from this assigned worktree's `backend/nrt_backend/__init__.py`.
The primary `backend/.venv` was initially checked and lacks PyYAML; the root `.venv`
has all declared backend/test dependencies, so no new environment was needed.

Reproduce from the assigned worktree in PowerShell:

```powershell
$nrtPython = 'C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe'
$env:PYTHONPATH = "$(Join-Path $PWD 'backend');$(Join-Path $PWD 'backend/tests')"
# No disposable test database has been explicitly confirmed for this session.
Remove-Item Env:NRT_TEST_DATABASE_URL -ErrorAction SilentlyContinue
& $nrtPython -c "import nrt_backend; print(nrt_backend.__file__)"
& $nrtPython -m unittest test_recommendations_service test_recommendations_scoring test_recommendations_repository test_recommendations_handler test_semantic_relevance test_content_item_actions_handler test_content_item_state_repository test_content_item_contract_migration
$env:PYTHONPATH = Join-Path $PWD 'backend'
& $nrtPython -m unittest discover -s backend/tests -v
git diff --check
```

Results:

| Check | Result |
| --- | --- |
| Service regression before production fix | 10 methods; 15 failing boundary/heuristic subcases reproduce missing time details and the false fit claim |
| Service after fix | 10 passed |
| Semantic-focused run | 28 passed |
| Combined targeted run above | 70 tests; 69 passed, one skipped; no failures/errors |
| Full backend suite (run once) | 247 tests; 240 passed, seven skipped; no failures/errors |
| `git diff --check` | Passed |

Fixed fresh-item fixtures at 10 available minutes retain scores 0.5875, 0.65,
0.4625 and 0.40 for durations 5, 10, 11 and 40, respectively, plus 0.35 for a
fully matching Goal. Tests pin the selected IDs and these numeric scores rather
than recalculating expectations through production scoring helpers. They also
verify known-duration precedence over the short-summary heuristic, null durable
unknown duration, the six-minute long-summary estimate, and the five-minute
minimum at one minute available. Mode tests compare the complete shadow/fallback
response and event arguments against baseline while semantic ordering differs.
Existing stale/invalid cache, suppression and tie-break tests still pass.

All seven skips require an explicitly confirmed disposable NRT_TEST_DATABASE_URL:
one legacy contract/history workflow, three pagination tests, one embedding refresh
workflow, one podcast workflow and one semantic migration/cache workflow. It was
removed from the test process; no application DB configuration was used. Real
PostgreSQL storage/history compatibility remains unverified. Passing offline DDL
and disposition tests are narrower evidence, not substitutes for those workflows.

The consumer types `reason` as a string and renders it as text
(`apps/web/lib/recommendations-api.ts`, `apps/web/app/recommendations/page.tsx`).
No consumer contract concern was found, so no frontend build or browser test ran.

## Remaining acceptance and follow-up

After a separately approved integration/deployment, follow the feature
[manual test plan](test-plan.md#manual-acceptance-after-an-approved-deployment):
use known-duration content with shorter/equal/longer windows and matched/unmatched
Goals; verify one-minute unknown-duration behavior; compare each new response
reason with its stored event and inspect older/legacy events without altering them.
Check shadow/semantic/fallback only in configurations separately approved for
those modes. Real semantic cache availability and relevance quality remain outside
this explanation fix. Duration estimates and Goal attribution retain their existing
limitations; this change does not improve their underlying accuracy.

Shared-document follow-up for its owner: update the GET /recommendations/next
example in `docs/api-contracts.md` to
`Recent item that fits your 20-minute window. Estimated duration: 5 minutes; available: 20 minutes.`
and add a sentence that over-window estimates remain eligible and are described
as exceeding the window. The example currently omits the new time details. It was
left unchanged to respect shared-file ownership. Planning status/backlog updates
also remain with the planning owner.
