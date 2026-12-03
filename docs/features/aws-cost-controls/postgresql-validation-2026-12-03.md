# Disposable PostgreSQL validation

Date: 2026-12-03, America/Los_Angeles.
Unchanged HEAD/base: `db6c7497f8e116287771229707ada989521aa29c`.

## Result

All eight previously skipped PostgreSQL tests passed in each of the three local
compatibility copies. No backend changes were required to fix the real SQL tests.

| Copy | Tests passed | Skipped | Failures/errors | CloudFormation lint |
| --- | ---: | ---: | ---: | --- |
| Cost controls | 275 | 0 | 0 | Passed |
| Cost controls + Source Dispatch | 298 | 0 | 0 | Passed |
| Costs + Dispatch + time explanations | 303 | 0 | 0 | Passed |

These full runs include the eight database tests: legacy Content Item contract
migration/history, three pagination/ownership workflows, embedding refresh SQL
parity, cost Writer transaction recovery/owned identity SQL, podcast ingestion
through recommendations/actions, and semantic cache/migration behavior.

In particular, PostgreSQL accepted the bounded known-ID lookup SQL, ownership
checks returned the expected results, Writer recovered after a real constraint
failure and saved valid siblings, duplicate metadata stayed unchanged, and the
post-persistence podcast poll sent zero normalized messages. Each test managed
its own isolated schema and migrations in the new test database.

## Isolation and cleanup

The user explicitly authorized a disposable local database. The installed Docker
Desktop engine was initially stopped and inaccessible from the sandbox; it was
started outside the sandbox. No system PostgreSQL installation was needed.

- Image: `postgres:17-alpine`; observed server **PostgreSQL 17.12**.
- Image ID: `sha256:fa7e2700e906190f900a3c9d47e87f9032cfa38b60d9ac25129a357f85c2da8c`.
- Container: `nrt-cost-test-2f26ad8135d34f539b7804c9b9b7744d`.
- Database: `nrt_cost_test_245b5deca939425293544eb25922fa6d`.
- Only published binding: `127.0.0.1:56633` to container PostgreSQL.
- Random temporary credentials generated in memory; no URL/password was written
  into the repository or evidence files. App connection variables and inherited
  test URLs were removed from the test environment before supplying the new URL.
- Database identity and PostgreSQL major version were verified before tests.
- Data directory used a 512-MiB tmpfs with no host mount or persistent volume.
- No non-system test schemas remained after the full runs.
- The test container was stopped and removed; a filtered Docker check confirmed
  its absence. Docker's downloaded image remains cached for reuse. Other
  containers/images were not removed; Docker Desktop itself was left available.

**The app database was never used.** All application-schema creation/migration/
downgrade/cleanup in this run occurred only in the newly generated local database.
No AWS CLI, live worker, application deployment, background reactivation, Git
commit/merge/push, or sibling-worktree edit occurred. The shared `.venv` was used
read only with Python bytecode writes disabled. No repository dependency changed.

## Evidence and reproduction

Final test/lint logs and source hashes:
`dist/cost-compatibility-20261203-060449/manifest.json` and its six adjacent logs.
The manifest records PostgreSQL opt-in, zero skips, zero subprocess errors and
`changed_inputs_during_check: []`.

Lifecycle evidence:
`dist/nrt-cost-test-2f26ad8135d34f539b7804c9b9b7744d.json`, recording the verified
version/identity, `remaining_test_schemas: []`, `compatibility_exit_code: 0` and
`cleanup_complete: true`. Both evidence locations are ignored local artifacts.

From this cost-controls worktree, with Docker Desktop running and the primary
environment still available, repeat with:

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
& C:/data/rick/projects/next_right_thing/.venv/Scripts/python.exe scripts/Run-NrtDisposablePostgresTests.py
```

The runner creates a fresh container/database/password/loopback port, checks its
identity, invokes the compatibility runner with explicit disposable-DB opt-in,
checks schema cleanup and removes only its own container in a finally block.
It uses the `desktop-linux` Docker context and the two existing sibling paths.
No app configuration is used as a fallback. Initial setup may pull the test image.

## Remaining release boundary

The missing real-PostgreSQL validation is now complete. These are local
PostgreSQL 17.12 tests; the reported Aurora version was 17.9. Local execution
does not establish Aurora resume timing, AWS Data API transport/IAM behavior,
Secrets Manager rotation in AWS, deployed trigger state or actual billed savings.

Cost-first code remains uncommitted and separate from the sibling changes.
Actual integration/release still requires separate authorization and a refresh
if the reviewed source inputs change. Keep cloud background work paused until
approved deployment/live acceptance and any later explicit reactivation decision.
