$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$dir = New-Item -ItemType Directory -Force -Path 'outputs/offline'
$p = Start-Process -FilePath 'D:\anaconda3\python.exe' -ArgumentList '-u','scripts/offline_run.py' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput "$dir/run-$((Get-Date).ToString('yyyyMMdd-HHmmss')).log" -RedirectStandardError "$dir/error-$((Get-Date).ToString('yyyyMMdd-HHmmss')).log" -PassThru
Write-Output "Worker PID $($p.Id). See outputs/offline for logs."
