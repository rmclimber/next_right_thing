# Read-only. Run 15-20 minutes after disabling background work, keeping NRT closed.
[CmdletBinding()]
param([string]$Region = 'us-west-2')
$ErrorActionPreference = 'Stop'
function Invoke-NrtAws {
    param([string[]]$Arguments)
    $raw = & aws @Arguments --region $Region --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS command failed: $($Arguments[0..1] -join ' ')" }
    if ($raw) { ($raw -join "`n") | ConvertFrom-Json }
}
$identity = Invoke-NrtAws -Arguments @('sts','get-caller-identity')
if ($identity.Account -ne '704834316392') { throw 'Unexpected AWS account.' }
$instances = Invoke-NrtAws -Arguments @('rds','describe-db-instances','--filters','Name=db-cluster-id,Values=nrt-dev-database')
if (-not $instances.DBInstances) { throw 'No instances found for nrt-dev-database.' }
$endTime = [datetime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')
$startTime = [datetime]::UtcNow.AddHours(-1).ToString('yyyy-MM-ddTHH:mm:ssZ')
foreach ($instance in $instances.DBInstances) {
    foreach ($metric in @('ServerlessDatabaseCapacity','DatabaseConnections')) {
        $data = Invoke-NrtAws -Arguments @('cloudwatch','get-metric-statistics','--namespace','AWS/RDS','--metric-name',$metric,'--dimensions',"Name=DBInstanceIdentifier,Value=$($instance.DBInstanceIdentifier)",'--start-time',$startTime,'--end-time',$endTime,'--period','60','--statistics','Minimum','Maximum','Average')
        Write-Host "$($instance.DBInstanceIdentifier): $metric (latest 20 reported minutes; timestamps include timezone offset)"
        if (-not $data.Datapoints) { Write-Host 'No datapoints: inconclusive, not evidence of zero capacity.'; continue }
        $data.Datapoints | Sort-Object Timestamp | Select-Object -Last 20 Timestamp,Minimum,Maximum,Average | Format-Table -AutoSize
    }
}
Write-Host 'Sustained recent capacity of 0 confirms paused compute. Missing connection metrics while paused are expected.'
Write-Host 'This does not eliminate storage, secret storage, or VPC endpoint charges.'
