$src = Join-Path $PSScriptRoot "..\web"
$dst = Join-Path $PSScriptRoot "app\src\main\assets\web"

if (Test-Path $dst) {
    Remove-Item -Recurse -Force $dst
}
New-Item -ItemType Directory -Force -Path $dst | Out-Null
Copy-Item -Path (Join-Path $src "*") -Destination $dst -Recurse -Force
Write-Host "Synced client/web -> $dst"
