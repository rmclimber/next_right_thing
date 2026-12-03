# Implementation handoff: AWS cost controls

Prepared 2026-12-02, America/Los_Angeles. The user requested this worktree and prompt and will launch the implementation session themselves. Implement only after the user starts that session with this handoff.

## Workspace and authority

Worktree: C:/data/rick/projects/next_right_thing/dist/worktrees/aws-cost-controls
Branch: codex/aws-cost-controls
Pinned base: db6c7497f8e116287771229707ada989521aa29c
Primary planning checkout: C:/data/rick/projects/next_right_thing

Read AGENTS.md, docs/vision.md, docs/domain-model.md, docs/architecture.md, this feature's spec.md and test-plan.md, ENGINEERING.md, docs/content-item-ingestion.md, docs/deployment.md and relevant ADRs before significant edits. Run git status, git log -1, and git worktree list. The seeded feature documents and two operational scripts are intentional uncommitted handoff inputs. Do not copy other primary changes or billing exports. Read the primary planning records for newer coordination context; local copies are historical.

Produce a short implementation plan, then implement the smallest coherent changes in this worktree. Routine bounded policy decisions are delegated; document their rationale. Significant architecture changes require a proposed ADR and user approval before implementation. No new dependency is expected. Do not commit, merge, push, create a PR, deploy, invoke live workers, change AWS configuration, migrate an application DB, or enable background work without separate user authorization. Do not run AWS CLI from Codex; supply exact normal-PowerShell commands and requested output when needed. Do not launch sessions/subagents. Do not edit another worktree. Planning/backlog ownership remains in the primary chat.

## Cost incident and verified containment

November billing: $75.60 total, including Aurora compute $36.64, Secrets Manager requests $16.25, SQS requests $12.32, endpoint hours $7.20. User reports a $138 forecast and no app use for the preceding week; an acceptable numerical ceiling is not settled. At published pricing, secret request cost corresponds to about 3.25M calls. All 30 CloudTrail sample calls came from Content Item Writer over eight seconds, successfully fetching credentials. This is a sample, not proof of monthly caller attribution or successful database writes.

RSS Fetch currently sends all entries every two hours. Writer retrieves a secret and opens a connection per delivery before ON CONFLICT rejects duplicates. Retry/redelivery amplification is not yet ruled out. Embedding refresh also runs every two hours and accesses Aurora.

Live nrt-dev state, user-confirmed: Source Dispatch DISABLED; embedding refresh DISABLED; both SQS mappings Disabled. Aurora PostgreSQL 17.9 has min 0/max 1 ACU and 300-second auto-pause. Capacity remained zero at 06:39-06:57 Pacific on December 2, confirming paused compute during that interval. Do not change min capacity upward or keep idle connections open indefinitely. Fixed endpoint and storage costs remain. Queue messages can expire; no purge is authorized.

Original runtime backup (read only if needed):
C:/Users/rm/AppData/Local/Temp/nrt-cost-pause-ccba683e6fa14b2b9f4bf8491e1b0edd
scripts/Stop-NrtBackgroundWork.ps1 and Get-NrtIdleDatabaseMetrics.ps1 are seeded operational tools. They were syntax-checked, then run by the user in normal PowerShell. Do not execute their AWS operations here.

## Implementation sequence

1. Preserve the pause through deployments. Add a master background-processing parameter/control, default false, through existing CloudFormation and GitHub Environment plumbing. It must gate Source Dispatch schedule, embedding schedule, RSS Fetch mapping and Writer mapping. Master false must win even if legacy ENABLE_EMBEDDING_REFRESH is true. Absent values default disabled; handle configured string false correctly. Preserve the separate API/database deployment path and existing resources/data. Skipping an ingestion deployment is not a pause: existing enabled resources must be updated to disabled. Review every deployment entry point and prevent other workflow defaults from bypassing the gate. No enabling step or implicit reset during deployment. Keep a separately explicit embedding opt-in, safe by default.

2. Cache database credentials within each process with bounded expiry and rotation-aware invalidation/retry. Use the existing shared database helper, no new service/library. Bound cache lifetime and entry count; do not cache failures, expose secret data, or indefinitely reuse stale credentials. Invalidate/retrieve once on an actual authentication failure; do not turn arbitrary DB/network errors into secret retry storms. Keep a fresh credential fetch after expiry and safe behavior after failed rotation refresh.

3. Reuse a database connection within Writer batches while retaining per-record outcomes. Evolve ContentItemRepository and Writer instead of introducing a new persistence framework. Keep ownership validation, insert-only metadata, source-specific uniqueness and partial batch failures. An individual malformed/permanent record must not poison valid siblings; recover transaction state after statement errors. Broken connection handling must be bounded. Close batch connections before return so warm Lambdas do not prevent Aurora auto-pause. Preserve other repository callers and response contracts.

4. Reduce repeat feed processing before enqueueing duplicates. Use existing source/external identity and retain Writer uniqueness as the final correctness guard. Choose the smallest deterministic approach after reviewing bounded known-ID filtering and conditional HTTP validators. Conditional GET alone is insufficient for changed feeds containing mostly old entries or feeds without validators. Do not use publication time/newest-ID heuristics that discard late, undated or reordered entries. No unbounded DB read, one DB/secret call per entry, or durable marker advanced before successful publication. Preserve source ownership, legitimate new entries, retries after partial SQS send failure and existing duplicate metadata behavior. A bounded source-scoped existing-ID query using the existing Fetch Data API path may be simpler than a new seen-item store; quantify its request cost. If the chosen approach materially expands the accepted architecture, propose the ADR and seek approval before that expansion, continuing the first three independent fixes.

Add bounded operational counts for parsed/new/duplicate-suppressed/published/inserted/already-existing/failed as useful, using existing logs rather than new infrastructure. Logs must distinguish duplicate work from repeated failed writes and omit content bodies, credentials and sensitive parameters. Do not promise dollar savings from mocked tests.

## Ownership and verification

Expected code: infra/ingestion/ingestion.yaml, existing deployment workflows and tests, shared/database.py and tests, content_items/repository.py, Writer/RSS Fetch and their focused repositories/tests, feature-local docs, ingestion/deployment docs, minimal additive migration only if justified by the chosen design. No ranking/Goal/duration changes, database replacement, public DB, NAT, new queue, feature expansion or queue purging.

Use the existing primary .venv read-only if suitable. Set process-local PYTHONPATH to this worktree/backend and verify imports resolve here; never change shared editable registrations/packages. Use a local environment only if needed with declared dependencies. Real PostgreSQL tests require a confirmed disposable NRT_TEST_DATABASE_URL; never use app DB configuration or expose a connection string.

Follow the seeded test plan. Run focused tests, a full backend regression once, affected workflow/infrastructure tests and cfn-lint when available. Parse PowerShell scripts without running AWS. Check SQL behavior against disposable PostgreSQL if available; otherwise report the gap. Update documentation when behavior changes. Record cold/warm/expiry credential-call counts, connection counts per batch and queue sends across two identical feed polls and a mixed old/new poll. Run git diff --check.

## Pending slices and PR/release compatibility

The user explicitly confirms both December 1 slices have NOT been deployed. Both remain local/uncommitted on base db6c749; they are not part of this worktree.

- Source Dispatch: C:/Users/rm/.codex/worktrees/ab7e/next_right_thing.
  Reported 265 backend tests, seven PostgreSQL skips; dispatch 35 tests and cfn-lint passed. Changes handler/repository/tests, docs/content-item-ingestion.md and infra/ingestion/ingestion.yaml (SourceDispatchFunction.Timeout 60 -> 240). Keep that timeout/budget change separate. Cost controls overlap its template, docs and infrastructure assertions. Before either PR, refresh/reconcile against the chosen integrated base, retain paused conditions plus intended timeout, adapt schedule-state assertions, and rerun dispatch + cost infrastructure tests. Do not change this sibling worktree or copy its uncommitted patch. If integrating costs first, dispatch must carry the pause controls forward when refreshed.

- Time explanations: C:/Users/rm/.codex/worktrees/52c2/next_right_thing.
  Reported 247 backend tests, seven PostgreSQL skips. Changes recommendation service and service/semantic tests. No direct production-code overlap expected; shared credential helper changes still need combined recommendation/semantic fallback regressions. Its report flags a docs/api-contracts.md example follow-up for its owner. No need to merge it just to do costs.

Inspect sibling reports read-only if available. Treat recorded tests as historical, not validation of a combined tree. If paths are inaccessible, report the limitation without changing their config. Prepare a pre-PR compatibility checklist in the implementation report; user coordinates updates. Do not claim either slice deployed or fixed by this cost work.

Finish with changes, exact tests/skips, remaining decisions, compatibility/merge-order notes, user-run deployment/acceptance steps, how to verify all four disabled states and sustained zero idle capacity, residual fixed costs, and an explicit recommendation whether later background reactivation is justified. Keep changes uncommitted.
