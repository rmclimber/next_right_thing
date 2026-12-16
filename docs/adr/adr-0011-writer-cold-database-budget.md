# ADR-0011: Bound Writer work around a cold database

Date: 2026-12-16. Status: implemented locally; deployment not authorized.
Supersedes ADR-0010's five-second Writer connection timeout only.

User-observed telemetry places a Writer failure during Aurora's rise from zero;
the original exception is unknown. Give each Writer connection attempt up to
20 seconds and retain five-second statement timeout. Retain the 60-second Lambda
timeout, 180-second queue visibility, maximum two repository acquisitions, one
bounded authentication refresh, batch connection reuse, per-record commit and
partial SQS failures. No new resources or dependencies are introduced.

Before acquisition and before/after credential loading for each underlying
driver connection (including authentication refresh), require 35 seconds of
Lambda time. Before SQL on any connection, require 10 seconds. Budget exhaustion
returns the current and remaining records as failures. The admission threshold
does not bound DNS, multiple network addresses, SDK retries, commit or in-flight
operations; the Lambda timeout remains the hard outer bound and an invocation
timeout can cause entire-batch redelivery. Local invocations with context `None`
use the existing attempt cap without time admission; non-None malformed context
fails closed. Real Lambda supplies its timing method.

Writer logs fixed stages and categories plus a syntactically validated SQLSTATE,
without exception messages or sensitive data. `connect` denotes the entire
connection acquisition including secret retrieval; it does not establish a
database timeout or Aurora resume. SQS handles retries, with no internal replay
of a failed item. A 20-second bound cannot guarantee recovery within one attempt.
Default-false schedules/mappings and separate embedding opt-in remain in force.
Live wake timing, actual SQS redelivery and resulting cost require separately
approved operational validation.
