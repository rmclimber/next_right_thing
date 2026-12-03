# Run manually in the normal PowerShell environment with AWS SSO credentials.
# Disables only the four known nrt-dev background components. No queues/data are deleted.
[CmdletBinding()]
param([string]$Region = 'us-west-2')
$ErrorActionPreference = 'Stop'

function Invoke-NrtAws {
    param([string[]]$Arguments)
    $raw = & aws @Arguments --region $Region --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS command failed: $($Arguments[0..1] -join ' ')" }
    if ($raw) { ($raw -join "`n") | ConvertFrom-Json }
}

$identity = Invoke-NrtAws -Arguments @('sts', 'get-caller-identity')
if ($identity.Account -ne '704834316392') { throw 'Unexpected AWS account; nothing changed.' }
$schedule = Invoke-NrtAws -Arguments @('scheduler', 'get-schedule', '--name', 'nrt-dev-embedding-refresh', '--group-name', 'default')
$rule = Invoke-NrtAws -Arguments @('events', 'describe-rule', '--name', 'nrt-dev-source-dispatch')
$writerId = 'a02cf36c-5d15-4dfe-9e7d-9d02944d79a2'
$fetchId = '2091b30f-762a-4e07-84eb-307cd9ef61a0'
$writer = Invoke-NrtAws -Arguments @('lambda', 'get-event-source-mapping', '--uuid', $writerId)
$fetch = Invoke-NrtAws -Arguments @('lambda', 'get-event-source-mapping', '--uuid', $fetchId)
if ($writer.FunctionArn -ne "arn:aws:lambda:${Region}:704834316392:function:nrt-dev-content-item-writer" -or
    $fetch.FunctionArn -ne "arn:aws:lambda:${Region}:704834316392:function:nrt-dev-rss-fetch") {
    throw 'Unexpected mapping targets; nothing changed.'
}

$backup = Join-Path ([IO.Path]::GetTempPath()) ('nrt-cost-pause-' + [guid]::NewGuid().ToString('N'))
[IO.Directory]::CreateDirectory($backup) | Out-Null
$utf8 = [Text.UTF8Encoding]::new($false)
$snapshots = @{ schedule = $schedule; rule = $rule; writer = $writer; fetch = $fetch }
foreach ($name in $snapshots.Keys) {
    [IO.File]::WriteAllText((Join-Path $backup "$name.json"), ($snapshots[$name] | ConvertTo-Json -Depth 50), $utf8)
}
# Preserve all supported settings: UpdateSchedule otherwise resets omitted options.
$request = [ordered]@{}
foreach ($field in @('Name','GroupName','ScheduleExpression','StartDate','EndDate','Description','ScheduleExpressionTimezone','State','KmsKeyArn','Target','FlexibleTimeWindow','ActionAfterCompletion')) {
    $property = $schedule.PSObject.Properties[$field]
    if ($null -ne $property -and $null -ne $property.Value) { $request[$field] = $property.Value }
}
$request['GroupName'] = 'default'
$request['State'] = 'DISABLED'
$updateFile = Join-Path $backup 'schedule-disabled.json'
[IO.File]::WriteAllText($updateFile, ($request | ConvertTo-Json -Depth 50), $utf8)
Write-Host "Original settings saved in $backup"

# Stop Writer first to contain credential/database work; already running work can finish.
Invoke-NrtAws -Arguments @('lambda','update-event-source-mapping','--uuid',$writerId,'--no-enabled') | Out-Null
Write-Host 'Writer disable requested.'
Invoke-NrtAws -Arguments @('lambda','update-event-source-mapping','--uuid',$fetchId,'--no-enabled') | Out-Null
Write-Host 'RSS Fetch disable requested.'
Invoke-NrtAws -Arguments @('events','disable-rule','--name','nrt-dev-source-dispatch') | Out-Null
Invoke-NrtAws -Arguments @('scheduler','update-schedule','--cli-input-json',"file://$updateFile") | Out-Null

$finalRule = Invoke-NrtAws -Arguments @('events','describe-rule','--name','nrt-dev-source-dispatch')
$finalSchedule = Invoke-NrtAws -Arguments @('scheduler','get-schedule','--name','nrt-dev-embedding-refresh','--group-name','default')
$finalWriter = Invoke-NrtAws -Arguments @('lambda','get-event-source-mapping','--uuid',$writerId)
$finalFetch = Invoke-NrtAws -Arguments @('lambda','get-event-source-mapping','--uuid',$fetchId)
[pscustomobject]@{ Dispatch=$finalRule.State; EmbeddingRefresh=$finalSchedule.State; Writer=$finalWriter.State; RssFetch=$finalFetch.State; Backup=$backup } | Format-List
Write-Host 'Disabling is transitional. If needed, rerun only the read-only status commands after a minute.'
Write-Host 'New ingestion/embedding updates are paused. Queued messages still expire under their retention policy.'
Write-Host 'CloudFormation must reflect this pause before another deployment. No data was purged.'
