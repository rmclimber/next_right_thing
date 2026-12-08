# Source Dispatch refresh and compatibility report

Date: 2026-12-08, America/Los_Angeles.
Base: main `c7f47592cecebbcaa6da0900a1ef945f3aeb7b72`, fetched before refresh.
Branch: `codex/source-dispatch-resume`.
Worktree: `C:/data/rick/projects/next_right_thing/dist/worktrees/source-dispatch-resume`.

## Result and scope

Publication update: the user authorized the Dispatch commit and PR as `rmclimber`
on 2026-12-08, after the refresh/validation below. No merge or deployment is
authorized. Statements about unstaged/uncommitted state below record the refresh
checkpoint before that publication request.

Refreshed the existing December 1 Dispatch implementation against integrated
cost controls and the planning refresh. All changes remain local and uncommitted.
No merge, push, PR, deployment, live invocation, AWS CLI, application DB migration
or background activation was performed. The original Dispatch worktree at
`C:/Users/rm/.codex/worktrees/ab7e/next_right_thing` was read only; its input hashes
were retained and checked. Primary planning files, raw exports and time-explanation
worktree were not edited. No dependency, schema, service, permission or architecture
change was needed.

The carried-over handler/repository retain the same bounded policy: at most three
Data API source reads, retry only DatabaseResumingException, 5/10-second waits,
explicit 2/60-second SDK timeouts with one SDK attempt, a 210-second local read
deadline and 30-second dispatch reserve. Validate the whole response before any
send; propagate other errors, exhaustion and SQS send failures. No internal replay
of a partial send loop is added. Deadline checks cannot interrupt an in-flight
request or guarantee arbitrary source counts fit the reserve.

The ingestion template has exactly one change against main: Source Dispatch's
timeout **60 -> 240 seconds**. Master and embedding defaults remain false, the
two schedules and two SQS mappings retain their existing gates, and embedding
still requires both opt-ins. Existing cost runtime and deployment workflow files
are untouched. Source-specific insert-only uniqueness and partial batch outcomes
remain in the integrated Writer/Fetch implementation.

The ingestion documentation combines the new retry/budget policy with the existing
pause warning, duplicate-suppression and batch/cache guidance. Feature spec/test
plan identify the refreshed base and separate approval needed for live acceptance.
The original implementation report/handoff are preserved as historical evidence.

## Validation

- Focused Dispatch repository/handler/infrastructure run: **36 passed**. Includes
  a new infrastructure regression for the 240-second budget alongside both
  default-false controls, both gated schedules and both gated queue mappings.
- Full refreshed backend: **299 passed, zero skips or failures**.
- Disposable copy with the pending time-explanation service and its two test
  modules: **304 passed, zero skips or failures**. This is compatibility evidence;
  those changes are excluded from this Dispatch patch and remain uncommitted in
  their own worktree.
- cfn-lint passed for the refreshed template and the explanation compatibility
  copy. Existing cost infrastructure tests cover absent/false/true master and
  embedding combinations, all four resources, both workflow entry points and
  pause reconciliation when database deployment is disabled.
- All eight PostgreSQL tests ran against a newly created loopback-only PostgreSQL
  17.12 Docker container. No app configuration was used to select the target.
  The shared Python environment was read only; PYTHONPATH resolved each tested
  copy's backend. The test database/container is removed after testing.

Local evidence is retained under this worktree's ignored `dist/` directory:
`dispatch-focused.log`, `refresh-inputs.json`, and dated `dispatch-compatibility-*`
folders with complete test/lint logs and input hashes. The matching
`nrt-cost-test-*.json` records local DB identity, schema cleanup and container
removal. The initial full tests passed but the surrounding provenance check
flagged documentation edits made during the run; documentation was finalized
before the final stable-input confirmation run. No runtime test failed.

Final stable-input confirmation: `dist/dispatch-compatibility-20261208-053857/manifest.json`;
both backend and both lint subprocesses exited zero with `changed_inputs: []`.
Lifecycle evidence: `dist/nrt-cost-test-93a59d2d398f4d27a8e2447067f07e17.json`,
recording compatibility exit zero, no remaining test schemas and cleanup complete.
Feature documentation links and whitespace checks passed. Nothing is staged and
HEAD remains at the stated main baseline. The final patch is limited to this
slice's twelve files, including its historical handoff/report and refresh report.

Reproduce the focused run from this worktree with normal PowerShell:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) 'backend'
$env:PYTHONDONTWRITEBYTECODE = '1'
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe -m unittest discover -s backend/tests -p 'test_source_dispatch*.py' -v
```

For the full suite, supply only a confirmed disposable NRT_TEST_DATABASE_URL and
run unittest discovery for all of `backend/tests`. The local ignored helper
`dist/RunDispatchPostgres.py` provisions the disposable container and invokes
`dist/CheckDispatchCompatibility.py` to check this worktree plus the separate
explanation copy. Never substitute the app database.

## Remaining acceptance and release boundary

Do not enable schedules or queue consumers as part of deployment. Keep both
background controls false. A later commit/PR, merge or deployment needs separate
authorization. Refresh/rerun affected checks if main or either reviewed slice
changes before release.

After separately approved deployment, verify the correct code and 240-second
timeout together, all four disabled states, usable APIs and sustained zero idle
Aurora capacity. A separately approved bounded invocation/delivery window is needed
to establish actual Aurora resume recovery, SDK wire behavior and end-to-end queue
delivery. Follow [the test plan](test-plan.md#post-release-acceptance-separate-authorization).
Warm success and local PostgreSQL tests do not establish Aurora wake timing,
regional AWS permissions or dollar savings. No queue purge or exactly-once
dispatch claim is introduced.
