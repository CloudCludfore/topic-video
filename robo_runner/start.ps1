# Bật robo runner trên Windows host (127.0.0.1:8320).
# Token lấy từ biến môi trường ROBO_RUNNER_TOKEN, hoặc từ topic-video/.env; nếu chưa có thì tạo mới và ghi vào .env.
# Không in giá trị token / key ra màn hình.
$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$repo = Split-Path $here -Parent
$envFile = Join-Path $repo ".env"

if (-not $env:ROBO_RUNNER_TOKEN -and (Test-Path $envFile)) {
    $line = Get-Content $envFile | Where-Object { $_ -match '^\s*ROBO_RUNNER_TOKEN\s*=' } | Select-Object -Last 1
    if ($line) { $env:ROBO_RUNNER_TOKEN = ($line -split '=', 2)[1].Trim().Trim('"') }
}
if (-not $env:ROBO_RUNNER_TOKEN) {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $env:ROBO_RUNNER_TOKEN = -join ($bytes | ForEach-Object { $_.ToString("x2") })
    Add-Content -Path $envFile -Value "`nROBO_RUNNER_TOKEN=$($env:ROBO_RUNNER_TOKEN)" -Encoding utf8
    Write-Host "Đã tạo ROBO_RUNNER_TOKEN mới trong .env (cần 'docker compose up -d' lại để container nhận)."
}
if (-not $env:CLIPROXY_API_KEY) { Write-Host "Cảnh báo: chưa có biến CLIPROXY_API_KEY (chỉ ảnh hưởng kiểm tra proxy)." }

$venv = Join-Path $here ".venv"
$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path (Join-Path $venv "Scripts\uvicorn.exe"))) {
    $ErrorActionPreference = "Continue"  # pip ghi cảnh báo ra stderr
    if (-not (Test-Path $py)) { python -m venv $venv }
    & $py -m pip install -q --disable-pip-version-check -r (Join-Path $here "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "pip install lỗi" }
    $ErrorActionPreference = "Stop"
}

Set-Location $here
$ErrorActionPreference = "Continue"  # uvicorn ghi log ra stderr
& $py -m uvicorn server:app --host 127.0.0.1 --port 8320 --no-access-log
