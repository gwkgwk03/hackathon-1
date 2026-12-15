# Launch the unified CampusOne portal (:5000) and all three standalone apps (:5001, :5002, :5003)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Error "Virtual environment not found at $python"
    exit 1
}

$apps = @(
    @{ Name = "CampusOne Unified Hub (:5000)"; Script = (Join-Path $root "app.py"); Dir = $root; Url = "http://127.0.0.1:5000" },
    @{ Name = "CampusBus Kerala (:5001)"; Script = (Join-Path $root "campusbus-kerala\app.py"); Dir = (Join-Path $root "campusbus-kerala"); Url = "http://127.0.0.1:5001" },
    @{ Name = "Campus Skill Exchange (:5002)"; Script = (Join-Path $root "campus-skill-exchange\app.py"); Dir = (Join-Path $root "campus-skill-exchange"); Url = "http://127.0.0.1:5002" },
    @{ Name = "CampusFix (:5003)"; Script = (Join-Path $root "campusfix\app.py"); Dir = (Join-Path $root "campusfix"); Url = "http://127.0.0.1:5003" }
)

$procs = @()
foreach ($app in $apps) {
    $p = Start-Process -FilePath $python -ArgumentList $app.Script -WorkingDirectory $app.Dir -PassThru -WindowStyle Minimized
    $procs += $p
    Write-Host "Started $($app.Name) [PID $($p.Id)] -> $($app.Url)"
}

Write-Host ""
Write-Host "Common landing page (Unified): http://127.0.0.1:5000"
Write-Host "Static landing file:           $root\landing.html"
Write-Host "Press Enter in this window to stop all 4 servers..."
Read-Host | Out-Null

foreach ($p in $procs) {
    Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
}
Write-Host "All servers stopped."
