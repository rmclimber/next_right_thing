# Controlled ingestion acceptance — development

Prepared 2026-12-09 at local main `754250e`. Not executed by Codex.
Run in normal PowerShell with your AWS SSO session. This is a manually stepped
test of Fetch → SQS → Writer → persistence. All four automatic triggers remain
disabled. It does not test Source Dispatch or automatic SQS event-source delivery.
Do not run concurrently with another operator, deployment or ingestion invocation.

## Scope and preparation

Use a new dedicated Content Source owned by your test user and a private object
in an existing S3 bucket you control in us-west-2. No public bucket policy is
needed: Fetch receives a one-hour presigned URL. Choose the bucket explicitly;
do not use an application code object's key. The unique prefix below prevents
overwriting an existing artifact. Presigned URLs and raw queue bodies stay local.

The test inserts three clearly labeled articles into your account, updates the
test source's health, and deletes only successfully processed test queue messages.
It never purges a queue or enables a mapping. Keep the Content Source and items
for evidence, then archive the source through NRT. Item archiving is supported
by the authenticated actions API; the user reports no direct UI control.

Stop after any unexpected result. Limit the active test to 30 minutes and at
most five Fetch and two Writer invocations. Do not keep retrying a failed run.
An Aurora resume failure is possible; use NRT once to wake it, then retry only
after reviewing the saved response. Recheck the queue before retrying a Fetch
that may have published partially.

## 1. Local setup and state capture

From the repository root, use one PowerShell session for all steps:

```powershell
$ErrorActionPreference = 'Stop'
$region = 'us-west-2'
$bucket = Read-Host 'Existing private test-object bucket in us-west-2'
$run = 'cost-acceptance-' + [guid]::NewGuid().ToString('N')
$out = Join-Path (Get-Location) "dist/local-evidence/aws-cost-controls/$run"
New-Item -ItemType Directory -Path $out -Force | Out-Null
$key = "nrt-acceptance/$run/feed.xml"
$utf8 = [Text.UTF8Encoding]::new($false)
function Save-Json($name, $value) {
    [IO.File]::WriteAllText((Join-Path $out $name), ($value | ConvertTo-Json -Depth 50), $utf8)
}
function Aws-Json([string[]]$Arguments) {
    $raw = & aws @Arguments --region $region --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS command failed: $($Arguments[0]) $($Arguments[1])" }
    if ($raw) { ($raw -join "`n") | ConvertFrom-Json }
}
$identity = Aws-Json @('sts','get-caller-identity')
if ($identity.Account -ne '704834316392') { throw 'Unexpected account' }
$queue = (Aws-Json @('sqs','get-queue-url','--queue-name','nrt-dev-normalized-content-items')).QueueUrl
function Capture-State($label) {
    $rule = Aws-Json @('events','describe-rule','--name','nrt-dev-source-dispatch')
    $schedule = Aws-Json @('scheduler','get-schedule','--name','nrt-dev-embedding-refresh','--group-name','default')
    $fetch = Aws-Json @('lambda','list-event-source-mappings','--function-name','nrt-dev-rss-fetch')
    $writer = Aws-Json @('lambda','list-event-source-mappings','--function-name','nrt-dev-content-item-writer')
    Save-Json "$label-states.json" @{rule=$rule; schedule=$schedule; fetch=$fetch; writer=$writer}
    if ($rule.State -ne 'DISABLED' -or $schedule.State -ne 'DISABLED') { throw 'Schedule enabled' }
    foreach ($mappings in @($fetch,$writer)) {
        if (@($mappings.EventSourceMappings).Count -ne 1 -or
            $mappings.EventSourceMappings[0].State -ne 'Disabled') { throw 'Unexpected mapping state/count' }
    }
    $attrs = Aws-Json @('sqs','get-queue-attributes','--queue-url',$queue,'--attribute-names','All')
    Save-Json "$label-queue.json" $attrs
    $attrs.Attributes
}
Capture-State 'before'
$startUtc = [datetime]::UtcNow
```

Require visible, not-visible and delayed queue counts all zero before proceeding.
Counts are approximate: repeat the capture after a quiet minute. If there is
backlog, stop; do not purge it or enable consumers. These commands assume the
repository's dev resource names; missing resources are a stop condition.

## 2. Controlled feed and owned Content Source

```powershell
function Publish-Feed([int]$Count) {
    $entries = foreach ($i in 1..$Count) {
        "<item><guid isPermaLink=`"false`">${run}-${i}</guid><title>NRT acceptance ${run} item ${i}</title><link>https://example.com/${run}/${i}</link><description>Controlled cost acceptance article.</description></item>"
    }
    $xml = '<rss version="2.0"><channel><title>NRT acceptance</title><link>https://example.com/</link><description>Controlled fixture</description>' + ($entries -join '') + '</channel></rss>'
    [IO.File]::WriteAllText((Join-Path $out 'feed.xml'), $xml, $utf8)
    & aws s3 cp (Join-Path $out 'feed.xml') "s3://$bucket/$key" --content-type application/rss+xml --region $region --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw 'Feed upload failed' }
}
Publish-Feed 2
$feedUrl = & aws s3 presign "s3://$bucket/$key" --expires-in 3600 --region $region
if ($LASTEXITCODE -ne 0) { throw 'Presign failed' }
$feedUrl = ($feedUrl -join '').Trim()
```

In NRT, create a dedicated RSS Content Source named with `$run`, using `$feedUrl`
as its URL. Capture its ID and owning user's Cognito `sub` from the authenticated
Content Source API response in browser developer tools (Network). The source
response does not expose user_id; obtain the Cognito sub from /me or the user
pool. Do not export authorization headers or tokens. This is a real owned source.

```powershell
$sourceId = Read-Host 'Dedicated Content Source id'
$userId = Read-Host 'Owning user_id from Content Source response'
$null = [guid]::Parse($sourceId)
Save-Json 'test-context.json' @{run=$run; sourceId=$sourceId; userId=$userId; startUtc=$startUtc}
```

The same object key and URL are used throughout; replacing its bytes changes the
feed without changing identities. The URL expires after the test; archive the
source afterward. These article links deliberately point to example.com.

## 3. Invoke Fetch and process only its messages

```powershell
function Invoke-TestLambda($function, $label, $payload) {
    $inputPath = Join-Path $out "$label-input.json"
    Save-Json "$label-input.json" $payload
    $responsePath = Join-Path $out "$label-response.json"
    $meta = Aws-Json @('lambda','invoke','--function-name',$function,'--invocation-type','RequestResponse','--log-type','Tail','--cli-binary-format','raw-in-base64-out','--payload',"fileb://$inputPath",'--cli-read-timeout','90',$responsePath)
    Save-Json "$label-metadata.json" $meta
    if ($meta.LogResult) {
        $logs = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($meta.LogResult))
        [IO.File]::WriteAllText((Join-Path $out "$label-log.txt"), $logs, $utf8)
        Write-Host $logs
    }
    if ($meta.FunctionError) { throw "Lambda error: inspect $responsePath" }
    $response = Get-Content -Raw $responsePath | ConvertFrom-Json
    if ($null -eq $response.batchItemFailures -or @($response.batchItemFailures).Count -ne 0) {
        throw "Unexpected response or failed records: inspect $responsePath"
    }
}
function Fetch-Pass($label) {
    $job = @{user_id=$userId; content_source_id=$sourceId; url=$feedUrl}
    Invoke-TestLambda 'nrt-dev-rss-fetch' $label @{Records=@(@{messageId=$label; body=($job | ConvertTo-Json -Compress)})}
}
function Write-TestMessages($label, [int]$Expected) {
    $received = Aws-Json @('sqs','receive-message','--queue-url',$queue,'--max-number-of-messages','10','--wait-time-seconds','20','--visibility-timeout','300')
    Save-Json "$label-received.json" $received
    $messages = @($received.Messages)
    if ($messages.Count -ne $Expected) { throw 'Unexpected receive count; stop and let visibility expire. Do not delete messages.' }
    foreach ($m in $messages) {
        $body = $m.Body | ConvertFrom-Json
        if ($body.user_id -ne $userId -or $body.content_source_id -ne $sourceId -or
            $body.external_id -notmatch ('^' + [regex]::Escape($run) + '-[123]$')) {
            throw 'Non-test message; stop without deleting or processing it'
        }
    }
    $records = @($messages | ForEach-Object { @{messageId=$_.MessageId; body=$_.Body} })
    Invoke-TestLambda 'nrt-dev-content-item-writer' $label @{Records=$records}
    # Inspect Writer summary BEFORE acknowledgement: inserted must equal Expected,
    # already_existing/rejected/failed must all be zero for this first delivery.
    if ((Read-Host 'Type ACK after checking the saved Writer summary') -cne 'ACK') { throw 'Not acknowledged' }
    foreach ($m in $messages) {
        Aws-Json @('sqs','delete-message','--queue-url',$queue,'--receipt-handle',$m.ReceiptHandle) | Out-Null
    }
}
Fetch-Pass 'pass1-fetch'
# Require parsed=2 new=2 duplicate_suppressed=0 published=2 skipped=0 failed=0.
Write-TestMessages 'pass1-writer' 2
Fetch-Pass 'pass2-fetch'
# Require parsed=2 new=0 duplicate_suppressed=2 published=0 skipped=0 failed=0.
Publish-Feed 3
Fetch-Pass 'pass3-fetch'
# Require parsed=3 new=1 duplicate_suppressed=2 published=1 skipped=0 failed=0.
Write-TestMessages 'pass3-writer' 1
Fetch-Pass 'pass4-fetch'
# Require parsed=3 new=0 duplicate_suppressed=3 published=0 skipped=0 failed=0.
Capture-State 'after'
```

Run these calls one at a time and inspect each summary before the next call.
SQS may return fewer messages than requested; stop rather than invoke Writer
with an incomplete batch. On a receive mismatch the messages become visible
again in five minutes; inspect saved bodies locally before deciding recovery.
Acknowledgement must occur within that five-minute window with current receipt
handles. If it expires, stop and recover explicitly; do not blindly rerun the block.
The Lambda HTTP status alone is insufficient: function errors and partial failures
are checked separately. INFO summaries may be truncated from the 4-KiB log tail;
if absent, use CloudWatch Logs for that invocation and stop until verified.

## 4. Persistence, idle and evidence

In NRT, verify exactly three distinct test articles and a healthy test source.
Capture their IDs, source ID, external identities and titles from the Content
Items API responses; paginate/filter locally as needed. Verify metadata did not
change on repeat polls. Store a redacted result locally, without bearer tokens.
Archive the test source, then close NRT and DB clients. If the UI lacks item
archive controls, the three items remain eligible until archived through the
authenticated POST /content-items/{id}/actions API; record that cleanup remains.
After 15–20 quiet minutes:

```powershell
.\scripts\Get-NrtIdleDatabaseMetrics.ps1 -Region $region | Tee-Object -FilePath (Join-Path $out 'idle-after.txt')
$endUtc = [datetime]::UtcNow
Save-Json 'test-window.json' @{startUtc=$startUtc; endUtc=$endUtc}
# Remove ONLY this run's fixture object. Versioned buckets may retain a prior version.
& aws s3 rm "s3://$bucket/$key" --region $region --no-cli-pager
if ($LASTEXITCODE -ne 0) { throw 'Fixture cleanup failed' }
```

Require both schedules and both mappings still disabled, final normalized queue
counts zero after settling, and sustained recent Aurora capacity min/max/average
zero. Missing metrics are inconclusive. Preserve local evidence; do not commit
raw URLs, queue bodies, receipt handles or account exports.

Return: four Fetch summaries, two Writer summaries, item identity/count evidence,
before/after trigger and queue states, invocation timestamps/errors/durations,
and post-test capacity rows. Successful path: four Fetch calls, two Writer calls,
three sends, three inserts, seven persisted duplicates suppressed across passes
2–4 (2+2+3), zero failures/rejections.

## Limits: credential and connection costs

The count summaries directly establish suppression and persistence. They do not
count GetSecretValue calls or connection opens. A two-item Writer batch exercises
reuse but does not independently measure it. Warm process reuse is not guaranteed.
Do not claim a numerical cache/connection saving from these logs or this tiny bill.
Existing local PostgreSQL tests validate batch behavior; live per-batch connection
counts remain unmeasured without additional targeted instrumentation.

For supporting secret-read evidence, after CloudTrail delivery catches up, run:

```powershell
$trail = Aws-Json @('cloudtrail','lookup-events','--lookup-attributes','AttributeKey=EventName,AttributeValue=GetSecretValue','--start-time',$startUtc.ToString('o'),'--end-time',$endUtc.ToString('o'))
Save-Json 'secret-read-events-local.json' $trail
$trail.Events | ForEach-Object {
    $e = $_.CloudTrailEvent | ConvertFrom-Json
    [pscustomobject]@{Time=$e.eventTime; Issuer=$e.userIdentity.sessionContext.sessionIssuer.arn; Error=$e.errorCode}
} | Format-Table -AutoSize
```

Return only timestamp/issuer/error rows attributable to the Writer role. Other
API/Data API activity must not be counted as Writer reads. Missing events are
inconclusive; warm caches may yield zero reads. This is corroboration, not a
controlled before/after benchmark. Use complete subsequent daily costs for
operating-cost acceptance, and agree a numerical ceiling/cadence separately.

References: [Lambda invoke](https://docs.aws.amazon.com/cli/latest/reference/lambda/invoke.html),
[SQS receive](https://docs.aws.amazon.com/cli/latest/reference/sqs/receive-message.html),
[SQS acknowledgement](https://docs.aws.amazon.com/cli/latest/reference/sqs/delete-message.html).
