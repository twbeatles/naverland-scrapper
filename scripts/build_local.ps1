# 로컬 PyInstaller 빌드 (격리 가상환경 사용).
# Usage:
#   powershell -File scripts/build_local.ps1             # onedir  → dist/naverland/
#   powershell -File scripts/build_local.ps1 -OneFile    # onefile → dist/naverland_onefile.exe
#   powershell -File scripts/build_local.ps1 -OneFile -Slim   # Chromium 번들 제외
#
# 전역 Python 대신 .venv-ci 만 사용하므로 전역에 충돌 패키지가 있어도 빌드가 오염되지 않는다.
param(
  [switch]$OneFile,
  [switch]$Slim,
  [switch]$SkipTests
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

$venvPython = Join-Path (Get-Location) ".venv-ci\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  Write-Host "격리 환경이 없어 먼저 만듭니다." -ForegroundColor Yellow
  powershell -File scripts/setup_build_env.ps1
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$env:PYTHONNOUSERSITE = "1"
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:NAVERLAND_SKIP_PLAYWRIGHT_BROWSER_CHECK = "1"
$env:QT_QPA_PLATFORM = "offscreen"

Write-Host "== Qt binding check =="
& $venvPython -I -c "import sys; sys.path.insert(0, '.'); from src.utils.preflight import find_qfluentwidgets_binding_mismatch as f; e = f(); print(e or 'OK'); sys.exit(1 if e else 0)"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not $SkipTests) {
  Write-Host "== Tests =="
  & $venvPython -m pytest -q
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$env:NAVERLAND_ONEFILE = if ($OneFile) { "1" } else { "0" }
$env:NAVERLAND_BUNDLE_CHROMIUM = if ($Slim) { "0" } else { "1" }

Write-Host "== Rust ports (fast-anything) =="
if (Get-Command fast-anything -ErrorAction SilentlyContinue) {
  # R4: ARM64 Python에는 x86_64 pyd가 로드되지 않는다("DLL load failed").
  # VS Installer에서 "MSVC ARM64/ARM64EC build tools"를 설치하고 aarch64
  # 툴체인을 쓴다. Git Bash의 `link`는 coreutils라 MSVC 링커를 가리므로
  # 포트 빌드는 반드시 PowerShell(또는 VS Developer Prompt)에서 실행한다.
  $arch = (& $venvPython -c "import platform; print(platform.machine())").Trim()
  if ($arch -eq "ARM64") {
    $env:RUSTUP_TOOLCHAIN = "stable-aarch64-pc-windows-msvc"
    Write-Host "ARM64 Python detected; using RUSTUP_TOOLCHAIN=$env:RUSTUP_TOOLCHAIN"
  }
  # 릴리스와 같은 순서(scan → port → build). 새 클론·재스캔 뒤에는
  # .fast/state.json이 비어 build만으로는 아무것도 빌드되지 않는다.
  & fast-anything scan -- python .fast_probe_workload.py
  if ($LASTEXITCODE -ne 0) {
    Write-Host "fast-anything scan failed; frozen app will use pure Python fallback." -ForegroundColor Yellow
  } else {
    foreach ($id in @(
      'src.core.services.fin_land_codec.lz_decompress_from_uri',
      'src.core.services.fin_land_codec.decode_layer_stack',
      'src.core.services.fin_land_codec.parse_fin_map_link',
      'src.core.services.map_geometry.build_grid_sweep_coords'
    )) {
      & fast-anything port $id
      if ($LASTEXITCODE -ne 0) {
        Write-Host "fast-anything port $id failed; frozen app will use pure Python fallback." -ForegroundColor Yellow
        break
      }
    }
    if ($LASTEXITCODE -eq 0) {
      & fast-anything build
      if ($LASTEXITCODE -ne 0) {
        Write-Host "fast-anything build failed; frozen app will use pure Python fallback." -ForegroundColor Yellow
      } else {
        $pyds = @(Get-ChildItem .fast/lib -Filter 'fa_*.pyd' -ErrorAction SilentlyContinue)
        Write-Host "Built $($pyds.Count) Rust port(s)."
        if ($pyds.Count -eq 0) {
          Write-Host "No built ports; frozen app will use pure Python fallback." -ForegroundColor Yellow
        }
      }
    }
  }
} else {
  Write-Host "fast-anything not found; frozen app will use pure Python fallback." -ForegroundColor Yellow
}

Write-Host "== PyInstaller =="
& $venvPython -m PyInstaller --clean --noconfirm naverland-scrapper.spec
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "== Frozen preflight =="
$exe = Get-ChildItem dist -Recurse -Filter "*.exe" | Where-Object { $_.Name -like "naverland*" } | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($null -eq $exe) { throw "PyInstaller did not create an EXE" }
& $exe.FullName --preflight
if ($LASTEXITCODE -ne 0) { throw "Frozen preflight failed" }
Write-Host "Build OK: $($exe.FullName)"
