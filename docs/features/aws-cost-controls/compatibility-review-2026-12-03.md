# Cost-first compatibility review

Date: 2026-12-03, America/Los_Angeles.
Base/unchanged HEAD: `db6c7497f8e116287771229707ada989521aa29c`.
User decision: cost controls first. Authority: local code reconciliation and
compatibility tests; no commit, merge, push or deployment.

## Outcome

**PostgreSQL follow-up completed:** after the user authorized a new disposable
local database, all three complete suites passed with **zero skips**: 275, 298
and 303 tests respectively. The test container was removed and the app database
was never used. See [the PostgreSQL validation report](postgresql-validation-2026-12-03.md).
The eight-skip table below records the earlier offline runs.

No code incompatibility was found in the tested compositions. The cost-first
production patch stays separate. Dispatch's timeout adjustment and the later
explanation fix were applied only to disposable validation copies under this
worktree's ignored `dist/`. Both sibling worktrees and primary planning files
were read only. No Git integration, AWS invocation, package installation, database
migration or background activation occurred.

The shared template needs an explicit reconciliation: retain all cost controls
and change only `SourceDispatchFunction.Timeout` from 60 to 240 when Dispatch is
later included. Cost-only retains 60. The combined copies retain disabled master
and embedding defaults, both gated mapping states, both gated schedules and the
database-disabled existing-stack pause path. The tests evaluate the full control
matrix; no schedule assertion needed changing in the current Dispatch tests.

## Checks completed

- [x] Select cost controls as the first release candidate.
- [x] Compare both sibling implementations directly with the pinned base. Dispatch
  has six tracked changes (four Python files, the template and ingestion document),
  plus its infrastructure test and feature documents. Explanations has three
  tracked Python changes plus feature documents. No unexpected tracked differences
  were found. Git status in either sibling reports "this operation must be run in
  a work tree"; their configuration was left untouched. Direct byte comparisons
  normalize CRLF/LF and do not depend on those checkouts' Git configuration.
- [x] Build cost-only, cost+Dispatch and all-three copies. Overlay only the known
  owned files; verify the sibling template changes only the Dispatch timeout.
  Preserve cost's pause, deduplication, batch and cache code in every copy.
- [x] Reconcile ingestion documentation by retaining the pause warning and cost
  guidance while including Dispatch's timeout/resume policy and manual acceptance
  instructions in the later copies. Correct the cost-only manual invocation
  guidance: successful dispatch returns no result payload, so check invocation
  metadata/logs rather than expecting a populated success object.
- [x] Prepare the explanation owner's API example follow-up in the all-three copy:
  include estimated/available minutes and state that over-window items remain
  eligible. This is reserved for the later explanation release; the cost-first
  API document is not changed by it.
- [x] Run complete backend regressions and cfn-lint for all three copies, including
  dispatch budget/retry, recommendation, semantic/fallback, cost, and workflow
  infrastructure coverage. Record content hashes and verify inputs stayed stable
  during each run.
- [x] Run whitespace checks on the active cost patch. Documentation-only refinements
  after the regression run do not change the tested backend/template content.

## Test evidence

| Validation copy | Tests run | Passed | PostgreSQL skips | Failures/errors | cfn-lint |
| --- | ---: | ---: | ---: | ---: | --- |
| Cost only | 275 | 267 | 8 | 0 | Passed |
| Cost + Dispatch | 298 | 290 | 8 | 0 | Passed |
| Cost + Dispatch + time explanations | 303 | 295 | 8 | 0 | Passed |

Used the primary `.venv` read only. Each subprocess received a `PYTHONPATH`
pointing exclusively to its copy's backend; Python bytecode writes were disabled.
The runner removes `NRT_TEST_DATABASE_URL` by default and requires explicit
`--use-disposable-test-database` opt-in before passing a supplied URL. No disposable
URL was supplied for these runs.

The eight skips are the contract migration, three pagination tests, embedding
refresh PostgreSQL parity, cost transaction/identity SQL, podcast vertical slice,
and semantic cache/migration vertical slice. Their full names and reasons are in
the logs. Real PostgreSQL SQL/rollback/query-plan behavior remains unverified.

Evidence directory:
`dist/cost-compatibility-20261203-054207/`, containing `manifest.json`,
`cost-only-tests.log`, `cost-and-dispatch-tests.log`, `all-three-tests.log` and
one cfn-lint log for each copy. All backend and lint subprocesses exited zero.
The manifest reports `changed_inputs_during_check: []` and records SHA-256 hashes
of the source files read, including sibling inputs.

The first run used an unsupported `python -m cfnlint` invocation: backend tests
passed but lint did not execute. The runner was corrected to call the installed
`cfn-lint` executable beside the Python interpreter, then all three checks passed.
Use the final evidence directory above, not the earlier `054118` attempt.

Reproduce from the cost-controls worktree with normal PowerShell:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe scripts/Check-NrtCostCompatibility.py --dispatch-worktree C:/Users/rm/.codex/worktrees/ab7e/next_right_thing --explanations-worktree C:/Users/rm/.codex/worktrees/52c2/next_right_thing
```

The runner creates a new output directory, checks the expected source-change
boundaries, composes the template/docs explicitly, and executes local tests/lint.
It never runs AWS CLI or a Git mutation. No new test dependency is introduced.

## What remains

- [x] Create a disposable local database and run the PostgreSQL checks. Completed
  on PostgreSQL 17.12 with zero skips for all three copies; app database unused
  and test container removed. Evidence is in the linked follow-up report.
- [ ] After separate authorization for actual integration, refresh against the
  chosen then-current base and rerun these checks if the inputs change. The
  generated copies are evidence and review aids, not a merged release branch.
  Dispatch's owner must carry the pause controls forward; the later timeout must
  remain 240. The explanation API documentation follow-up is prepared in the copy.
- [ ] After separate release authorization, verify GitHub Environment master and
  embedding settings are false, all four live components are disabled, API behavior
  works, and recent idle Aurora capacity remains zero. No live setting was read
  or changed in this review; follow the implementation report's user-run commands.

The user does not need to reconcile YAML or interpret test internals manually.
The local compatibility work is complete to the available offline test boundary.
Keep background work paused; live acceptance and the numerical cost
ceiling/refresh cadence remain outstanding before reactivation.
