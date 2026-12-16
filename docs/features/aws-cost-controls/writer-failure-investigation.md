# Writer failure investigation — 2026-12-15

Status: user-run read-only cloud checks returned 2026-12-16. Local baseline `754250e`.
No AWS CLI was executed by Codex. Preserve the existing pause, queues, fixture
evidence and application data. No test invocation or reactivation is required.

## Known evidence

User-returned telemetry: the request-ID CloudWatch log filter returned `[]`;
the reason is unknown. Aurora capacity was zero in each reported minute from
06:35 through 06:43 Pacific, then ranged from 0 to 0.5 ACU in the 06:44 minute
and was 0.5 in the 06:45 minute. The failure was at 06:44:51 Pacific. A
Writer-role GetSecretValue event occurred at 06:44:46; the returned row shows
no error code. DatabaseConnections had no datapoints for 06:35–06:45 and zero
for 06:46–06:49. Missing datapoints do not establish zero connections.

Interpretation: a cold resume overlapping the failed invocation is supported
by the timing, and the five-second interval from the secret-read event to the
failure is consistent with the configured five-second connect timeout. It does
not prove the connection began at the event time or that it timed out: the
exception and exact connection timing are unavailable. Successful later manual
retry does not independently confirm the cause. A targeted diagnostic and bounded
resume-handling design is the proposed next slice; implementation is not
authorized by this investigation.

At 2026-12-10 14:44:51 UTC, Writer invocation request ID
`f4fbee9e-7b88-4f50-bf12-db7ffa045674` logged `inserted=0`, `failed=1` for
message `79c447be-c062-4d35-88d9-0a5236b5a486`. The handler returned a partial
batch failure; the message was not acknowledged. On December 11 the user retried
and received `inserted=1`, then acknowledged it. This establishes recovery, not
the failure's cause or whether SQS automatic redelivery works. Test delivery was
manual. Source Dispatch and queue mappings remained outside the test.

The user reused `pass1-writer-b-retry` on the later attempt. Its local log,
metadata, input and response files were overwritten by the runbook helper;
the original failure text survives in conversation, and CloudWatch may retain
the original invocation. Do not overwrite the remaining local evidence.

Code review: `ContentItemRepository._write_connection()` uses a five-second
connection timeout and a five-second statement timeout. The Writer catches any
unhandled persistence exception and intentionally logs neither its type nor its
message. Thus connection timeout, resumed Aurora, network, secret retrieval,
transaction and other failures cannot be distinguished from this log. A batch
has two connection-open attempts overall, but a single record is not replayed
inside the invocation. Automatic SQS redelivery is the normal retry mechanism;
this run manually retried a record. Tests cover mocked failures and partial-batch
handling; they do not reproduce the observed AWS incident.

## Read-only checks for the user

In normal PowerShell, after SSO login. Times below are UTC and bound the failed
invocation. Commands do not access the database, invoke workers or alter triggers.
Output may contain identifiers: review before sharing; never share credentials,
tokens, request bodies, presigned URLs or raw CloudTrail events.

1. Retrieve the existing Writer messages around the incident, filtered to the
   invocation request ID. The invocation's INFO/ERROR messages use JSON logs;
   system logs may be absent because the template sets system logging to WARN.

```powershell
$investigationRegion = 'us-west-2'
$investigationStart = [DateTimeOffset]::Parse('2026-12-10T14:43:00Z').ToUnixTimeMilliseconds()
$investigationEnd = [DateTimeOffset]::Parse('2026-12-10T14:47:00Z').ToUnixTimeMilliseconds()
aws logs filter-log-events --log-group-name '/aws/lambda/nrt-dev-content-item-writer' --start-time $investigationStart --end-time $investigationEnd --filter-pattern '"f4fbee9e-7b88-4f50-bf12-db7ffa045674"' --query 'events[].{Time:timestamp,Message:message}' --output json --region $investigationRegion
```

Return only sanitized event messages. No events can mean retention, permissions,
or filter mismatch; it does not mean the invocation did not happen. The known
handler message alone cannot reveal the exception.

2. Inspect Aurora capacity and connections around the failure. This uses
   CloudWatch, not an application database connection. Retrieve capacity and
   connections independently; absent data is inconclusive.

```powershell
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ServerlessDatabaseCapacity --dimensions Name=DBInstanceIdentifier,Value=nrt-dev-database-1 --start-time '2026-12-10T14:35:00Z' --end-time '2026-12-10T14:50:00Z' --period 60 --statistics Minimum Maximum Average --output json --region $investigationRegion
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name DatabaseConnections --dimensions Name=DBInstanceIdentifier,Value=nrt-dev-database-1 --start-time '2026-12-10T14:35:00Z' --end-time '2026-12-10T14:50:00Z' --period 60 --statistics Minimum Maximum Average --output json --region $investigationRegion
```

Return timestamp and min/max/average rows. Capacity zero just before the failure
would support a resume hypothesis; nonzero does not prove the database was
ready for that connection. Neither result identifies the thrown exception.

3. Review Writer-role Secrets Manager management events in the same window.
   This command prints only event time, issuer ARN and error code, not the full
   event. CloudTrail lookup is regional, may be delayed, and the absence of a
   read is compatible with a warm credential cache.

```powershell
$eventsJson = aws cloudtrail lookup-events --lookup-attributes AttributeKey=EventName,AttributeValue=GetSecretValue --start-time '2026-12-10T14:35:00Z' --end-time '2026-12-10T14:50:00Z' --output json --region $investigationRegion
if ($LASTEXITCODE -ne 0) { throw 'CloudTrail lookup failed' }
$events = ($eventsJson | Out-String | ConvertFrom-Json).Events
$events | ForEach-Object {
    $event = $_.CloudTrailEvent | ConvertFrom-Json
    $issuer = $event.userIdentity.sessionContext.sessionIssuer.arn
    if ($issuer -like '*nrt-dev-content-item-writer*') {
        [pscustomobject]@{Time=$event.eventTime; Issuer=$issuer; Error=$event.errorCode}
    }
} | Format-Table -AutoSize
```

Return the sanitized rows, or state that none were returned. Successful secret
retrieval does not establish database connection success. Failure may provide
an actionable lead but requires checking time and role attribution.

## Decision after evidence

- If existing evidence identifies a cause, reproduce that failure locally where
  practical and prepare a narrowly scoped correction with tests.
- If it remains ambiguous, propose a small diagnostic change: log an allowlisted
  failure stage and safe exception category/SQLSTATE (when available), without
  exception messages, SQL, user data, credentials or endpoints. Test redaction,
  retry/ack behavior and a mixed batch. This would require a separate approved
  feature implementation/deployment; do not assume categorization alone proves
  Aurora resume caused this incident.
- Do not extend timeouts, change retries, turn on schedules, or repeat live
  ingestion merely to test the hypothesis without a bounded approved plan.
  Recheck idle capacity after any future application or database access.
