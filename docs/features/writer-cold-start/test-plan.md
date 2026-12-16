# Writer cold database handling test plan

Local implementation at baseline `754250e`: full backend unittest discovery
ran 313 tests successfully with eight PostgreSQL-dependent skips on 2026-12-16.
Those skips are not live or disposable-PostgreSQL acceptance.

- Given a cold connection succeeds inside the configured bound, a batch inserts
  valid items, reuses its connection, commits each record and closes the connection.
- Given a connection attempt fails, its record appears in `batchItemFailures`;
  a later sibling may use the remaining acquisition, and no failed record is
  internally replayed. Exhaustion marks all affected records for SQS retry.
- Given an available-time value immediately below, exactly at, and above the
  proposed connection and existing-connection thresholds, admission follows
  the specification. Budget exhaustion returns all unprocessed IDs, without
  losing records or spending an extra connection attempt. Cover missing and
  malformed timing context according to the chosen explicit fallback.
- Given credential retrieval fails or an authentication refresh occurs, calls,
  time assumptions and secret refresh remain bounded; non-auth failures do not
  cause credential refresh. Verify that the 20-second timeout cannot multiply
  invisibly through the refresh path; report any unbounded driver behavior.
- Given a statement or commit failure, rollback/recovery and sibling outcomes
  preserve existing per-record semantics, duplicate idempotency and ownership.
  Validate real transaction behavior with a disposable PostgreSQL database where
  available; never use the application database for automated tests.
- Given sensitive strings in exception messages and fields, emitted logs contain
  only fixed stage/category values and validated SQLSTATE; test both known and
  unknown errors and ensure secrets, item data, SQL, URLs and hostnames never
  occur in output. A generic error must not be asserted to be Aurora resume.
- Given paused configuration and the existing infrastructure, both schedules
  and mappings remain disabled by default, embedding remains opt-in, Writer
  Lambda timeout is 60 seconds, queue visibility is 180 seconds, and partial
  batch responses and maximum concurrency remain configured.
- Run focused Writer, credential, repository and infrastructure tests, followed
  by appropriate backend regression and whitespace checks. Report skips and
  environment limitations; do not claim live wake or redelivery from unit tests.

Separately approved live acceptance must exercise a deliberately paused Aurora
instance, record capacity, attempt outcomes, actual automatic SQS delivery and
redelivery where applicable, secret reads, queue counts and idle recovery. Use
a controlled fixture and cost/time cap; preserve unrelated queued messages.
