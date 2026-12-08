# Recommendation time-explanation refresh

Date: 2026-12-08, America/Los_Angeles.
Base: main `1b79ff1a49648aa8c694a029cfbe99b475669568`.
Branch: `codex/recommendation-time-explanations`.
Worktree: `C:/data/rick/projects/next_right_thing/dist/worktrees/recommendation-time-explanations`.

## Scope and behavior

Publication update: after the refresh/validation below, the user authorized this
feature's commit and PR as `rmclimber` on 2026-12-08. No merge or deployment was
authorized. The remaining untracked primary-checkout handoff was archived with
SHA-256 verification in an ignored `dist/pull-recovery-2026-12-08-time-explanations-*`
folder before publication, leaving main's working tree clean. The preserved
prompt matches this feature copy, which is included in the requested commit.
Statements about uncommitted state below describe the earlier refresh checkpoint.

Refreshed the existing December 1 implementation against main, which now includes
both cost controls and Source Dispatch resume handling. Changes remain local and
uncommitted. No commit, merge, push, PR, deployment, AWS CLI, live worker or app DB
migration was performed. The original explanation worktree, primary checkout,
recovery folders and other feature worktrees were left untouched.

Only `_reason` changes in production Python: every new reason exposes the resolved
estimate and available minutes. Baseline reasons claim fit only at or below the
window and say exceeds otherwise. Goal attribution/recency remain as before;
shadow and semantic fallback serve the corrected baseline; successful semantic
wording retains both time values. Scores, ranking, eligibility, duration resolution,
suppression, tie-breaking and historical events are unchanged. An AST comparison
confirms the remainder of the service is identical to main.

The API example now includes both time values and describes over-window eligibility.
The owner-reported documentation follow-up is complete. Response fields and UI
contracts do not change. No new dependency, migration or architecture was needed.

Infrastructure, deployment workflows, shared credentials, ingestion and Source
Dispatch files are unchanged from main. The 240-second Dispatch timeout, bounded
resume policy, default-false master/embedding controls and both schedule/mapping
gates remain intact. No semantic mode, embedding generation or background work
is enabled by this text change.

## Validation

- Focused recommendation service: **10 passed**; semantic relevance/fallback:
  **28 passed**. Boundary matrices cover below/equal/over-window estimates,
  matching/unmatched Goals, known podcast and unknown-duration fallback, while
  pinning winner IDs/scores and response/new-event reason agreement.
- Full backend discovery on this actual refreshed worktree: **304 passed, zero
  skips or failures**, including all eight PostgreSQL tests and the integrated
  cost/Dispatch regressions. Final database provider: standalone Windows
  PostgreSQL 17.12, bound only to 127.0.0.1 with UTC and a unique test database.
- cfn-lint passed on the unchanged integrated ingestion template. Source/hash/
  scope, feature links and whitespace checks passed. The app database was unused.

Final logs/input hashes: `dist/recommendation-compatibility-20261208-062947/`,
with backend/lint exit zero and `changed_inputs: []`. Lifecycle evidence:
`dist/nrt-windows-postgres-aaae13b3693d40599877b96a2c3df503/manifest.json`, confirming
no remaining test schemas, server stopped and disposable data directory removed.

The first full attempt was interrupted when Docker changed versions and its
engine stopped; startup diagnostics reported a required WSL update. That failed
run is not counted as a pass. Validation continued using the portable Windows
runtime from EDB's official archive, verified against its
[published SHA-256](https://get.enterprisedb.com/postgresql/postgresql-17.12-3-windows-x64-binaries.zip.sha256).
No system service or WSL update was performed by Codex. Windows launcher pipe
handling was corrected in the ignored local helper; its two setup clusters were
stopped and removed. Before finishing, Docker responded again and a scoped check
confirmed the interrupted container was absent. No test database remains running.

Local provenance is retained under ignored `dist/refresh-inputs.json`, focused
logs and dated compatibility folders. The final helper `dist/RunNativePostgres.py`
creates a fresh isolated cluster/database/password/loopback port, runs
`dist/CheckRecommendationCompatibility.py` with its generated test URL, then
stops the server and removes its data directory. Downloaded binaries/archive
remain cached under ignored `dist/local-postgresql/17.12-3/` for reuse. The shared
Python environment is used read only, with
worktree-local PYTHONPATH and no bytecode writes or package registration changes.

For direct reproduction from this worktree, use a confirmed disposable
NRT_TEST_DATABASE_URL with process-local PYTHONPATH pointing at `backend`, then:

```powershell
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe -m unittest discover -s backend/tests -v
& C:/data/rick/projects/next_right_thing/.venv/Scripts/cfn-lint.exe infra/ingestion/ingestion.yaml
```

No frontend build/browser run is needed for this text-only backend change; the
consumer accepts and renders reasons as strings. Live wording, new stored-event
agreement and historical-event checks remain in the separately approved
[manual test plan](test-plan.md#manual-acceptance-after-an-approved-deployment).
Local tests do not establish deployed ranking mode, Bedrock availability,
recommendation usefulness or current cloud pause state.

## Recovery folders

The two primary-checkout `dist/pull-recovery-*` folders are local safety backups.
Their original handoff files and planning snapshots passed manifest hash checks;
the recovered handoff paths are now tracked on main. Nothing needs restoring or
committing from them. Do not copy the older versions over current tracked files.
Keep them as an archive for now; any later deletion is a separate cleanup decision.
No recovery files or raw billing exports were changed by this refresh.
