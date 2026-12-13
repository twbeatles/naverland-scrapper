# Mirrors .github/workflows/ci.yml locally (Windows).
# Usage: powershell -File scripts/ci_check.ps1
#
# Run this before every push that touches src/ui or tests — GitHub CI runs the
# same pyright + full pytest suite. UI helpers that wrap QWidget (e.g.
# prepare_page) must preserve concrete types (TypeVar) so attributes like
# CrawlerTab.table_list stay visible to pyright.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

# 격리 환경(.venv-ci, scripts/setup_build_env.ps1)이 있으면 그것만 쓴다.
# 전역 Python의 PySide6-Fluent-Widgets 등이 qfluentwidgets를 덮어써 검사가 오염되는 것을 막는다.
$venvPython = Join-Path (Get-Location) ".venv-ci\Scripts\python.exe"
function Test-PythonRuntime([string]$Executable) {
  if (-not (Test-Path -LiteralPath $Executable)) { return $false }
  try { & $Executable -c "import sys" *> $null } catch { return $false }
  return $LASTEXITCODE -eq 0
}
if (Test-PythonRuntime $venvPython) {
  $py = $venvPython
  $env:PYTHONNOUSERSITE = "1"
  Write-Host "Using isolated env: $py"
} elseif (Test-PythonRuntime (Join-Path (Get-Location) ".venv\Scripts\python.exe")) {
  $py = Join-Path (Get-Location) ".venv\Scripts\python.exe"
  $env:PYTHONNOUSERSITE = "1"
  Write-Host "Using working project env: $py (.venv-ci unavailable)"
} else {
  $py = "python"
  Write-Host "격리 환경(.venv-ci)이 없습니다. 'powershell -File scripts/setup_build_env.ps1' 로 만들면 전역 환경과 분리됩니다." -ForegroundColor Yellow
}

$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:NAVERLAND_SKIP_PLAYWRIGHT_BROWSER_CHECK = "1"
$env:QT_QPA_PLATFORM = if ($env:QT_QPA_PLATFORM) { $env:QT_QPA_PLATFORM } else { "offscreen" }

Write-Host "== Syntax check =="
& $py -m compileall -q app_entry.py src tests
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== Pyright =="
npx --yes pyright --pythonpath $py
if ($LASTEXITCODE -ne 0) {
  Write-Host "Pyright failed. Fix type errors before push (CI will fail on the same step)." -ForegroundColor Red
  exit $LASTEXITCODE
}

Write-Host "== Pytest (full suite, same as CI) =="
& $py -m pytest -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== Preflight =="
& $py -m src.utils.preflight
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "CI check passed."
