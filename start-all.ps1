$ErrorActionPreference = "SilentlyContinue"
$root = "C:\Users\zhanghaibo\WorkBuddy\2026-12-03-14-06-11\sc-enterprise"
$py = "C:\Users\zhanghaibo\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
$env:PYTHONUTF8 = "1"

$services = @(
    @{ Name="user-service";       Path="$root\services\user_service";       Port=8102 },
    @{ Name="asset-service";      Path="$root\services\asset_service";      Port=8101 },
    @{ Name="ai-service";         Path="$root\services\ai_service";         Port=8103 },
    @{ Name="compliance-service"; Path="$root\services\compliance_service"; Port=8104 },
    @{ Name="gateway";            Path="$root\gateway";                     Port=8200 }
)

foreach ($s in $services) {
    $conn = Get-NetTCPConnection -LocalPort $s.Port -State Listen -ErrorAction SilentlyContinue
    if ($conn) { Stop-Process -Id $conn.OwningProcess -Force }
}

Start-Sleep -Milliseconds 500

foreach ($s in $services) {
    $log = "$root\data\$($s.Name).log"
    Start-Process -FilePath $py -ArgumentList @("-m","uvicorn","main:app","--host","0.0.0.0","--port",$s.Port) `
        -WorkingDirectory $s.Path -RedirectStandardOutput $log -RedirectStandardError "$root\data\$($s.Name).err.log" -WindowStyle Hidden
    Write-Output "started $($s.Name) on $($s.Port)"
}
Start-Sleep -Seconds 2
Write-Output "ALL_SERVICES_STARTED"
