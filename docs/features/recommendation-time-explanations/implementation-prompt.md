# Implementation handoff: Truthful recommendation time explanations

You are one of two user-authorized implementation sessions for Next Right Thing. Implement this slice in the separate worktree assigned to this chat, through local verification and an implementation report. The user explicitly asked for these two implementations to proceed in parallel on 2026-12-01.

Read AGENTS.md, docs/vision.md, docs/domain-model.md, docs/architecture.md, then relevant feature documents and ENGINEERING.md before significant changes. Respect their precedence. Produce a short implementation plan, identify real ambiguities, and carry out the smallest coherent change. Routine wording/configuration choices below are delegated to you; significant architecture or product scope changes require approval and an ADR.

Run git status --short --branch, git worktree list and git log -1 before edits. Expected integrated baseline is db6c7497f8e116287771229707ada989521aa29c (or a descendant). If the worktree has an unexpected base or another session's changes, report it before altering them. The primary checkout C:/data/rick/projects/next_right_thing contains uncommitted planner-owned files; do not edit, stage, move, clean, or switch it. Its docs/planning/PROJECT_STATUS.md and DECISIONS.md can be read for current coordination context; your checkout may contain older copies.

Implement only within your assigned worktree. Do not commit, merge, push, create a PR, deploy, or migrate an application database without separate user approval. Do not execute AWS CLI commands from Codex. If AWS evidence is needed, give exact commands for the user's normal PowerShell and specify the output needed. Avoid live cloud calls for local tests.

One other session owns the other slice. Do not edit shared docs/planning files, docs/features/backlog.md, AGENTS.md, global design documents, dependencies/lockfiles or deployment workflows. No extra agent delegation is needed. Keep feature-specific spec.md, test-plan.md and implementation-report.md in your own feature directory. Copy this implementation prompt from the primary checkout to the same relative location in your worktree before editing it, so your change set retains its handoff. Only your assigned feature directory may be copied; do not copy shared planning changes.

Use the existing Python environment if available, without modifying its installation or editable-package registration shared by other sessions. Set process-local PYTHONPATH to this worktree's backend and verify the imported module resolves here. Otherwise create a worktree-local environment using existing declared dependencies. Never print credentials or connection strings. PostgreSQL integration tests require an explicitly confirmed disposable NRT_TEST_DATABASE_URL; do not infer authorization from an application DB configuration. Record unavailable integration checks as skipped/unverified.

Finish with changed files, behavior, exact verification/results, unresolved risks and manual acceptance instructions. Distinguish implemented locally, committed/integrated, deployed and manually validated. Leave all changes uncommitted for review.

## Objective and authorized behavior

Baseline recommendation reasons currently claim an item fits the available window regardless of resolved duration. Correct this user-visible claim using existing duration and available-time values, without changing which Content Item wins.

Own backend/nrt_backend/recommendations/service.py, focused recommendation service and semantic tests, and docs/features/recommendation-time-explanations/. Read candidates.py, scoring.py, repository.py, the existing recommendation feature/API docs, podcast spec/test plan, and semantic spec/tests for context. The other session owns Source Dispatch and ingestion operational docs; do not modify those.

Create a focused spec and Given/When/Then test plan first. Suggested wording policy: every new reason states "Estimated duration: X minutes; available: Y minutes." Baseline reasons may say the item fits only when X <= Y; when X > Y use neutral wording or explicitly state that it exceeds the window. Preserve existing recency and Goal-attribution information. Semantic reasons already report both values; preserve their truthful behavior and similarity wording. Choose clear final prose and record examples in the spec. Exact copy is delegated; do not pause for stylistic approval.

Keep duration resolution (known duration before summary heuristic), scores/weights, eligibility, diversity suppression, candidate pool, tie-breaking, relevance/Goal attribution and fallback behavior unchanged. An over-window episode must remain eligible and able to win. Do not rewrite historical Recommendation Events or change the response schema. Store the corrected reason only for new events. No UI, migration, inference, threshold, stopword, ranking, ingestion or embedding refresh changes.

## Behavioral verification

Cover below-window, equality, slightly over-window and substantially over-window cases, with and without a matching Goal. Include known podcast duration and unknown-duration heuristic fallback; boundary available time such as one minute should expose the existing five-minute fallback honestly. Exercise baseline, shadow, semantic success and semantic-to-baseline fallback. Verify selected IDs/scores and duration resolution remain unchanged for fixed fixtures, and the new event reason equals the response reason. Preserve legacy action/history behavior; tests should protect observable behavior rather than mirror string assembly.

Run targeted recommendation service/scoring/semantic tests and the relevant legacy/history tests. Then run the backend suite once if feasible; record PostgreSQL skips honestly. No frontend build is needed for a backend-text-only change unless inspection identifies a consumer contract concern. Run git diff --check. Update the feature spec/test plan and write a concise implementation report with sample reasons, test results and remaining live acceptance. If a broader existing document contains now-inaccurate time wording, propose the small follow-up in your report rather than collide with shared ownership.
