# AWS cost controls test plan

Use behavioral tests; implementation prompt contains environment and verification rules.

## Deployment containment

- Given absent settings or master false, when evaluating deployment inputs and infrastructure, then both schedules and both queue mappings are disabled, including when legacy embedding enable is true.
- Given master true, when embedding-specific control is false, then embedding remains disabled; explicit enable combinations behave as documented.
- Given previously enabled resources, when applying a paused configuration, then resources receive disabled states without deletion or skipped reconciliation.
- Given either pending slice is later integrated, when testing combined templates/workflow behavior, then pause conditions persist and intended dispatch timeout remains intact.

## Credentials and connections

- Given repeated warm connections within TTL, when requesting credentials, then reads are reused; expiry, distinct secrets and bounded capacity behave deterministically with fake time.
- Given rotated credentials, when authentication fails, then invalidation and one bounded refresh/reconnect recover, or final failure surfaces without a retry storm. Non-auth errors do not trigger repeated secret reads.
- Given secret-service failures, when repeated callers retry normally, then failed responses are not cached and no credential material is logged.
- Given a valid Writer batch, when persisting, then connection use is bounded per batch and connection closes before return.
- Given duplicates, malformed records, ownership violations, a statement error or a broken connection, then per-record outcomes/transaction recovery preserve valid siblings and retry only the intended records. Verify real SQL/rollback semantics with disposable PostgreSQL where available.

## Feed work and delivery

- Given an unchanged feed twice, then the second cycle sends no already-persisted items; include no-validator feeds and feeds whose HTTP body changes while identities remain the same.
- Given late/undated/reordered new entries or changed descriptions on old identities, then legitimate new entries enqueue, duplicate metadata stays unchanged, and date heuristics do not lose content.
- Given duplicate source entries or the same external ID under different owned sources/users, then identity/ownership behavior is correct.
- Given partial SQS send failure or worker failure, when retrying, then new content is not lost; Writer uniqueness still handles duplicate delivery.
- Given large feeds, then known-ID reads and SQS calls are bounded and no one-secret-read/DB-connection-per-entry path is introduced upstream.

## Evidence and manual acceptance

Record credential fetches, DB connections, queue sends, inserts/duplicates/failures for fixed cold/warm and two-poll fixtures. Run targeted tests, affected infrastructure/workflow assertions, full backend suite, cfn-lint if available and whitespace checks. PostgreSQL skips are explicit gaps, not passes.

Only after an approved deployment, verify both schedules and both mappings disabled, unchanged existing-item browsing/actions/recommendations, and sustained ServerlessDatabaseCapacity=0 while idle. Retain the user's pause backup. Compare subsequent daily actual billing/call volumes after billing catches up; do not extrapolate from an incomplete day or claim whole-bill savings from a sample.

## Automated coverage added 2026-12-02

- `test_cost_infrastructure.py`: default/false/true matrix across all four resources;
  embedding opt-in; both workflow entry points; database-disabled reconciliation;
  visible INFO counts without new queues/network resources.
- `test_cost_credentials.py`: cold/warm/expiry, isolation, LRU eviction, malformed
  and failed secret responses, rotation success/exhaustion and non-auth failures.
- `test_cost_writer.py`: real helper across cold/warm/expired batches; inserted/
  duplicate/rejected counts; rollback after statement/commit failures; bounded
  broken/open connection recovery; cleanup and per-record retry outcomes.
- `test_cost_feed.py`: no-validator and changed-body feeds, source/User identity,
  first duplicate metadata, late/undated/reordered entries, partial publication,
  Writer lag, byte/count bounds, malformed lookup and oversized-ID ownership.
- `test_podcast_pipeline.py`: disposable PostgreSQL tests cover actual identity SQL,
  ownership, rollback after a real constraint error, unchanged duplicate metadata
  and zero sends after persistence. They skip unless a confirmed disposable
  `NRT_TEST_DATABASE_URL` is set. Never substitute application configuration.

Final counts and commands are recorded in [the implementation report](implementation-report.md).
