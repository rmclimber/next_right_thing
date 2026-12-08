# Truthful recommendation time explanations test plan

## Refresh against integrated costs and Dispatch — 2026-12-08

The refreshed base is main `1b79ff1`. Run the focused service/semantic suites and
the full backend suite against a newly created disposable PostgreSQL database.
Existing cost and Dispatch infrastructure tests must still pass, including the
240-second timeout, disabled defaults and both schedule/queue gates. No background
work or application database access is required. Current evidence is recorded in
[the refresh report](refresh-report-2026-12-08.md); the December 1 runs below are
historical.

## Automated acceptance

- Given known podcast durations of 5, 10, 11 and 40 minutes and 10 minutes
  available, with and without a matching Goal, when baseline recommends, then
  each remains selectable, the reason states both values, only the first two
  claim fit, and the last two state that the estimate exceeds the window.
- Given those fixed fixtures and competing older Content Items, when recommending,
  then selected IDs, resolved durations and numeric scores retain their expected
  values, and exactly one new event receives the response reason.
- Given unknown article or podcast duration and a null, short or long summary,
  when recommending, then the five-minute minimum or word-count estimate is
  reported honestly, even with one minute available, and known duration stays null.
- Given older selected content, when explaining, then the existing `Content item`
  prefix and Goal attribution remain accurate.
- Given valid cached vectors in shadow mode, when recommending, then the served
  result and recorded event equal corrected baseline even if semantic ordering differs.
- Given successful semantic ranking across the time boundaries, with and without
  a matching Goal, when recommending, then existing similarity/ranking wording,
  both time values, selected ID and score are preserved; over-window items can win.
- Given missing/stale/invalid caches or a cache read failure in semantic mode,
  when recommending over-window content, then whole-pool fallback uses corrected
  baseline text and preserves the baseline winner/score and single event.
- Given recent recommendation history, when selecting again, then suppression and
  full-pool fallback remain unchanged. Given legacy `read_content_item` events,
  when applying actions or checking the contract, then existing compatibility and
  historical values remain intact.

Run focused service/scoring/semantic, repository/handler, disposition and legacy
contract tests, then the backend suite once. Use process-local PYTHONPATH pointing
at this worktree and verify the imported package path. Do not use live AWS calls.
Run PostgreSQL tests only with an explicitly confirmed disposable
NRT_TEST_DATABASE_URL; otherwise remove it from the test process and record skips.
Run `git diff --check`. No frontend build is required for a string-only change;
inspect the consumer contract for assumptions about exact text.

## Manual acceptance after an approved deployment

1. With an account containing a known-duration episode, arrange one eligible item
   (or account for recent-item suppression). Request windows below, equal to and
   above its duration. Confirm both numbers and truthful fits/exceeds wording.
2. Repeat with and without an active matching Goal and confirm Goal/recency prose.
3. Request one minute for unknown-duration content with a short summary. Confirm
   the existing five-minute estimate is exposed without a fit claim.
4. In separately approved shadow/semantic configurations, check baseline serving,
   successful similarity prose and baseline fallback when cache coverage is absent.
   Do not enable semantic mode or refresh embeddings solely for this text change.
5. Compare each response reason with its new stored event using an authorized
   read path; verify older reasons and legacy action names remain unchanged.

Local doubles do not establish real PostgreSQL persistence, deployed configuration
or browser acceptance. Record those separately in the implementation report.

## Local execution — 2026-12-01

Added three service tests (boundary matrix, unknown-duration matrix, old-content
recency) and two semantic service tests (shadow/fallback boundary matrix and
successful-semantic boundary matrix). Existing scoring, suppression, tie-break,
missing/stale/invalid cache, action and contract tests also ran.

- Initial service regression run: 10 test methods, 15 failing subcases with the
  old reasons; the unchanged existing tests passed. After the fix: 10 passed.
- Targeted recommendation/semantic/action/contract run: 70 tests, 69 passed,
  one PostgreSQL contract/history test skipped.
- Full backend run: 247 tests, 240 passed, seven PostgreSQL tests skipped.
- `git diff --check`: passed.

The [implementation report](implementation-report.md) records commands, environment,
skipped checks and remaining live acceptance. No real database, AWS or browser
acceptance is claimed.
