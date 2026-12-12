$ErrorActionPreference = "Stop"

Write-Host "Installing Astra Bloomberg Terminal..." -ForegroundColor Yellow
python -m venv .venv
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
.\.venv\Scripts\python.exe -m pip install --upgrade pip -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
.\.venv\Scripts\pip.exe install -e . -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nRunning quick smoke check (offline snapshot, zero API keys required)..." -ForegroundColor Cyan
.\.venv\Scripts\astraterm.exe quote NVDA --offline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`nReady! Launch the live Web Terminal:" -ForegroundColor Green
Write-Host "  .\.venv\Scripts\astra-terminal.exe launch"
