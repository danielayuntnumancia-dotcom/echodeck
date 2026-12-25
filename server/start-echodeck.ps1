$serverDir = $PSScriptRoot
$pythonExe = Join-Path $serverDir ".venv\Scripts\python.exe"
$logOut = Join-Path $serverDir "echodeck.log"
$logErr = Join-Path $serverDir "echodeck.err.log"

$existing = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like "*main.py*" -and $_.ExecutablePath -like "*echodeck*server\.venv*" }

if ($existing) {
    Write-Host "EchoDeck Host ya está ejecutándose (PID $($existing[0].ProcessId))."
    exit 0
}

Start-Process -FilePath $pythonExe `
    -ArgumentList "-u", "main.py" `
    -WorkingDirectory $serverDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput $logOut `
    -RedirectStandardError $logErr
