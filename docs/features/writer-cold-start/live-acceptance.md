# Bounded Writer live acceptance — development

Prepared 2026-12-16 from uncommitted changes on `754250e`; **not executed**.
The Writer changes must first be committed and deployed to development through
the separately approved release workflow. Preparation of this test authorizes
neither deployment nor execution. Record the deployed commit, workflow run and
Lambda artifact/hash before testing; the current deployed SHA is unverified.

## What this proves

One unique, owned fixture message travels through the real normalized-content
SQS queue and Writer mapping while Aurora is cold. We will observe the Writer
result, queue drain, persistence, and return to idle. If the first delivery fails
and the same message is automatically delivered again, the logs and queue data
can support redelivery acceptance. If it succeeds first time, redelivery is
**inconclusive**; do not sabotage credentials, network, or the database to force
failure. Local tests cover partial failures, not live SQS integration.

Use normal PowerShell and AWS SSO; Codex must not run AWS CLI. The commands
below act on the real development queue and temporarily enable its Writer mapping.
No deployment, other operator, producer or NRT use may run during the window.
Close NRT and database clients after creating the fixture source, and leave both
schedules and the Fetch mapping disabled throughout. This test creates one
clearly labeled Content Item and an SQS message; it never purges a queue.

## Release and fixture prerequisites

1. Review/approve/complete the ordinary commit, integration and development
   deployment separately. Verify the workflow deployed the Writer change and
   record commit, run URL, Lambda `CodeSha256` and last-modified timestamp.
   The current working tree is uncommitted; local test success is not deployment.
2. Agree a maximum test spend and active-window duration with the operator; the
   numeric budget is not established. Default operational limit below is **8
   minutes** with a hard operator stop if unexpected work appears. A spend cap
   cannot be enforced in real time using delayed billing; stop if runtime or
   observed activity exceeds the agreed bounds. No implicit standing activation.
3. Create a dedicated RSS Content Source in NRT, record its ID and your Cognito
   `sub`, then close NRT. The source need not be polled; this test sends a valid
   normalized message directly. Obtain the source ID from the Content Sources
   API response and the sub from `/me` or Cognito; keep tokens private. Use a
   unique identity and `https://example.com/` fixture URL. Do not use an archived
   source unless ownership and intended behavior have been checked.
4. Wait at least 15–20 minutes without NRT, database or worker access. Run
   `.\scripts\Get-NrtIdleDatabaseMetrics.ps1 -Region us-west-2` and require
   recent sustained min/max/average capacity zero for every instance. Missing
   metrics are inconclusive. Checking CloudWatch does not invoke the database.

## Preflight — read-only

Run from the repo root in the same normal PowerShell session throughout.
These commands require the existing dev account and region. The exact Lambda
code hash must match the **independently recorded deployed artifact**; the value
returned here alone does not identify which source revision was deployed.

```powershell
$ErrorActionPreference = 'Stop'
$testRegion = 'us-west-2'
function TestAwsJson([string[]]$ArgsList) {
    $raw = & aws @ArgsList --region $testRegion --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS operation failed: $($ArgsList[0]) $($ArgsList[1])" }
    if ($raw) { return (($raw -join "`n") | ConvertFrom-Json) }
}
$who = TestAwsJson @('sts','get-caller-identity')
if ($who.Account -ne '704834316392') { throw 'Unexpected account; stop' }
$rule = TestAwsJson @('events','describe-rule','--name','nrt-dev-source-dispatch')
$schedule = TestAwsJson @('scheduler','get-schedule','--name','nrt-dev-embedding-refresh','--group-name','default')
$fetchMappings = TestAwsJson @('lambda','list-event-source-mappings','--function-name','nrt-dev-rss-fetch')
$writerMappings = TestAwsJson @('lambda','list-event-source-mappings','--function-name','nrt-dev-content-item-writer')
$writerConfig = TestAwsJson @('lambda','get-function-configuration','--function-name','nrt-dev-content-item-writer')
$queueUrl = (TestAwsJson @('sqs','get-queue-url','--queue-name','nrt-dev-normalized-content-items')).QueueUrl
$queueInfo = TestAwsJson @('sqs','get-queue-attributes','--queue-url',$queueUrl,'--attribute-names','All')
$maps = @($writerMappings.EventSourceMappings | Where-Object { $_.EventSourceArn -eq $queueInfo.Attributes.QueueArn })
if ($rule.State -ne 'DISABLED' -or $schedule.State -ne 'DISABLED') { throw 'Schedule not disabled' }
if (@($fetchMappings.EventSourceMappings).Count -ne 1 -or $fetchMappings.EventSourceMappings[0].State -ne 'Disabled') { throw 'Unexpected Fetch mappings' }
if (@($writerMappings.EventSourceMappings).Count -ne 1 -or $maps.Count -ne 1 -or $maps[0].State -ne 'Disabled') { throw 'Unexpected Writer mapping' }
if ($writerConfig.Timeout -ne 60 -or $queueInfo.Attributes.VisibilityTimeout -ne '180' -or
    $maps[0].BatchSize -ne 5 -or $maps[0].FunctionResponseTypes -notcontains 'ReportBatchItemFailures') { throw 'Unexpected configuration' }
$writerMappingId = $maps[0].UUID
[pscustomobject]@{Rule=$rule.State; Schedule=$schedule.State; Fetch=$fetchMappings.EventSourceMappings[0].State; Writer=$maps[0].State; WriterMapping=$writerMappingId; CodeSha256=$writerConfig.CodeSha256; LastModified=$writerConfig.LastModified; QueueArn=$queueInfo.Attributes.QueueArn; Visible=$queueInfo.Attributes.ApproximateNumberOfMessages; InFlight=$queueInfo.Attributes.ApproximateNumberOfMessagesNotVisible; Delayed=$queueInfo.Attributes.ApproximateNumberOfMessagesDelayed} | Format-List
```

Require all four disabled, one expected mapping per function, all three queue
counts zero, and the correct deployed hash. SQS counts are approximate: repeat
the queue read after a quiet minute. If a queue has any backlog or an unexpected
mapping/producer exists, **stop**; do not purge or enable it. Review AWS account,
region and all other producers. The previous SQS count-zero observation does not
guarantee no producer can send later.

```powershell
$queueInfo = TestAwsJson @('sqs','get-queue-attributes','--queue-url',$queueUrl,'--attribute-names','All')
$queueInfo.Attributes | Select-Object ApproximateNumberOfMessages,ApproximateNumberOfMessagesNotVisible,ApproximateNumberOfMessagesDelayed
```

## Controlled delivery

Only after separate explicit approval for the test window, enter the owned
fixture identifiers locally. The fixture gets a unique external identity, so it
does not modify prior items. Record `$testRun` and the returned message ID, but
do not share message bodies or Cognito identifiers. These commands write only
under ignored `dist/local-evidence/`; they send one SQS message and enable only
the discovered Writer mapping. They do not activate Source Dispatch, Fetch or
embedding refresh.

```powershell
$testSourceId = Read-Host 'Dedicated owned Content Source UUID'
$testUserId = Read-Host 'Owning Cognito sub'
$null = [guid]::Parse($testSourceId)
if ([string]::IsNullOrWhiteSpace($testUserId)) { throw 'Missing user ID' }
$testRun = 'writer-acceptance-' + [guid]::NewGuid().ToString('N')
$testDir = Join-Path (Get-Location) "dist/local-evidence/aws-cost-controls/$testRun"
New-Item -ItemType Directory -Path $testDir -Force | Out-Null
$testBody = [ordered]@{user_id=$testUserId; content_source_id=$testSourceId; external_id=$testRun; title="NRT Writer acceptance $testRun"; url="https://example.com/$testRun"; summary='Controlled Writer acceptance fixture'; published_at=$null; discovered_at=[DateTimeOffset]::UtcNow.ToString('o')}
$testBodyPath = Join-Path $testDir 'message.json'
[IO.File]::WriteAllText($testBodyPath, ($testBody | ConvertTo-Json -Compress), [Text.UTF8Encoding]::new($false))
$testStart = [DateTimeOffset]::UtcNow
$testEnd = $testStart.AddMinutes(8)
$sentId = $null
try {
    $enabled = TestAwsJson @('lambda','update-event-source-mapping','--uuid',$writerMappingId,'--enabled')
    do {
        Start-Sleep -Seconds 5
        $current = TestAwsJson @('lambda','get-event-source-mapping','--uuid',$writerMappingId)
        if ([DateTimeOffset]::UtcNow -ge $testEnd) { throw 'Timed out waiting for Enabled' }
    } until ($current.State -eq 'Enabled')
    $sent = TestAwsJson @('sqs','send-message','--queue-url',$queueUrl,'--message-body',"file://$testBodyPath")
    $sentId = $sent.MessageId
    Write-Host "Sent test message ID $sentId at $([DateTimeOffset]::UtcNow.ToString('o')); deadline $($testEnd.ToString('o'))."
    Write-Host 'Observe logs and queue in another PowerShell window; this window disables the mapping at deadline.'
    while ([DateTimeOffset]::UtcNow -lt $testEnd) { Start-Sleep -Seconds 5 }
} finally {
    try {
        $null = TestAwsJson @('lambda','update-event-source-mapping','--uuid',$writerMappingId,'--no-enabled')
        Write-Host 'Writer mapping disable requested. Verify Disabled below.'
    } catch { Write-Warning 'Disable request failed: immediately run the recovery command below.' }
}
```

Do not close or suspend the PowerShell window during the active period. The
`finally` block is best effort: machine shutdown, shell termination, network or
credential failure can prevent it. The operator must independently monitor and
disable the mapping at the deadline; if PowerShell is interrupted or the
disable request fails, run immediately in a new authenticated window:

```powershell
aws lambda update-event-source-mapping --uuid YOUR_DISCOVERED_WRITER_MAPPING_UUID --no-enabled --region us-west-2
aws lambda get-event-source-mapping --uuid YOUR_DISCOVERED_WRITER_MAPPING_UUID --query '{State:State,Reason:StateTransitionReason}' --output table --region us-west-2
```

Replace the placeholder with the UUID captured in preflight. Repeat the second
command until `Disabled`; if it cannot be disabled, stop the test and investigate
before leaving it unattended. Do not run the older pause script without checking
its hard-coded UUIDs. In-flight invocations can finish after disabling.

## Observe without consuming messages

From a second PowerShell window in the same AWS account, record UTC timestamps,
queue counts and logs. These reads do not receive, delete or change messages.
Use a window covering `$testStart` through the final invocation. Lambda log
delivery can lag. The Writer's summaries do not include the SQS message ID in
successful records, so correlation relies on the confirmed isolated window,
one test message and no other producers; counts alone are not proof of identity.

```powershell
aws sqs get-queue-attributes --queue-url 'YOUR_QUEUE_URL_FROM_PREFLIGHT' --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible ApproximateNumberOfMessagesDelayed --output json --region us-west-2
aws logs tail '/aws/lambda/nrt-dev-content-item-writer' --since 20m --format short --region us-west-2
```

Replace the queue URL with the preflight value. If no logs arrive, investigate
after disabling; absence is inconclusive. For an initial failure, preserve the
first invocation's stage/category, request ID and timestamp. An SQS partial
failure can leave Lambda's Errors metric at zero, so inspect Writer summaries.
Because the visibility timeout is 180 seconds, allow for redelivery after the
first receive; SQS scheduling is not exact. Evidence of automatic redelivery
requires a failed invocation followed by another automatic invocation for the
isolated message and eventual result. A successful first invocation leaves that
question open. If an unexpected error, other producer or more than the one test
message appears, request disable immediately and preserve the queue.

## Final state and acceptance

After the mapping reports Disabled, re-run preflight state reads (the first
block) and capture all four states plus visible/in-flight/delayed counts. Wait
for in-flight work to settle. If any message remains, do not purge, acknowledge
or blindly re-enable: preserve its state and investigate, including message
retention. An approximate count of zero alone does not prove persistence.

Open NRT after the test and find exactly one item with the unique `$testRun`
title and identity; record its item ID and archive it with the authenticated
`POST /content-items/{id}/actions` API. Archive the test source. Opening NRT
can wake Aurora, so close it and database clients afterward; repeat the idle
metrics script after 15–20 minutes. Report all recent per-instance capacity
min/max/average rows, and all four trigger states. Missing data is inconclusive.

Capture the deployed source commit/artifact hash and workflow, pre/post state,
queue counts, UTC start/finish and message ID, Writer summaries/diagnostics,
item count and archive outcome, and Aurora capacity trend. Protect local raw
message and user identifiers; share sanitized summaries only. Stop and assess
whether live cold handling passed, failed, or was inconclusive. A warm first
attempt, an empty log, an uncertain deployed artifact or missing data is not
evidence of cold-start success. Confirm capacity was zero immediately before
the message was sent and rose during the isolated attempt; otherwise repeat only
under a separately approved window.

For cost evidence, record the test duration and CloudWatch Aurora capacity over
the entire window, Writer invocation/error counts and, after CloudTrail delivery,
Writer-role `GetSecretValue` event counts. Compare complete-day Cost Explorer
unblended costs and usage types with comparable paused days after billing catches
up. A single test's daily bill cannot isolate the test cost, and request counts
do not demonstrate a precise saving. Storage, endpoints and other fixed costs
continue while paused. No forecast or spend threshold is inferred.

For the completed UTC window, substitute the recorded timestamps in these
read-only commands (CloudWatch end time is exclusive). The instance name is
the development instance observed previously; enumerate all cluster instances
with the idle script if the cluster has changed. Use Writer-role CloudTrail
event filtering from the [investigation](../aws-cost-controls/writer-failure-investigation.md)
with the test window substituted; filter before sharing.

```powershell
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ServerlessDatabaseCapacity --dimensions Name=DBInstanceIdentifier,Value=nrt-dev-database-1 --start-time 'REPLACE_START_UTC' --end-time 'REPLACE_END_UTC' --period 60 --statistics Minimum Maximum Average --output json --region us-west-2
aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name Invocations --dimensions Name=FunctionName,Value=nrt-dev-content-item-writer --start-time 'REPLACE_START_UTC' --end-time 'REPLACE_END_UTC' --period 60 --statistics Sum --output json --region us-west-2
aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name Errors --dimensions Name=FunctionName,Value=nrt-dev-content-item-writer --start-time 'REPLACE_START_UTC' --end-time 'REPLACE_END_UTC' --period 60 --statistics Sum --output json --region us-west-2
```

## Open redelivery acceptance

If the cold attempt succeeds first time, mark automatic redelivery **not tested**.
Design a separate isolated test harness or fault-injection approach for approval;
it must demonstrate a first partial failure followed by automatic SQS redelivery
without changing production credentials, risking unrelated queued messages, or
creating an unbounded retry loop. No such harness is included or authorized here.
