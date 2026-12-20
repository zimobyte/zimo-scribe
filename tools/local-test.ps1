<#
  Zimo Scribe - run the whole build and test chain on your own Windows PC (no GitHub needed).

  Usage (PowerShell, or Git Bash):
      powershell -ExecutionPolicy Bypass -File tools/local-test.ps1            # unit tests + build + self-test
      powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -E2E       # ...plus the real end-to-end test
      powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -E2E -Urls "https://www.youtube.com/watch?v=XXXX"
      powershell -ExecutionPolicy Bypass -File tools/local-test.ps1 -Installer # ...plus the Setup file (needs Inno Setup 6)

  Everything is written to the folder "reports-local" (open reports-local\SUMMARY.txt first).
  The optional Gemini key is typed when asked, is kept only in this run, and is never written to disk.
#>
param(
  [switch]$E2E,
  [string]$Urls = "",
  [switch]$Installer,
  [switch]$SkipBuild,
  [switch]$AskGeminiKey
)
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$rep = Join-Path $root "reports-local"
New-Item -ItemType Directory -Force $rep | Out-Null
$summary = Join-Path $rep "SUMMARY.txt"
"Zimo Scribe local test - $(Get-Date -Format 'yyyy-MM-dd HH:mm')" | Out-File $summary -Encoding utf8
$script:failed = @()

function Say($t)  { Write-Host $t; $t | Out-File $summary -Append -Encoding utf8 }
function Step($t) { Say ""; Say "=== $t ===" }
function Ok($t)   { Say "  PASS  $t" }
function Bad($t)  { Say "  FAIL  $t"; $script:failed += $t }
function Run-Timed($file, $arguments, $seconds) {
  $p = if ($arguments) { Start-Process -FilePath $file -ArgumentList $arguments -PassThru } else { Start-Process -FilePath $file -PassThru }
  $null = $p.Handle
  if (-not $p.WaitForExit($seconds * 1000)) { $p.Kill($true); throw "Timed out after $seconds seconds: $file $arguments" }
  return $p.ExitCode
}

# ---- 1. Python ----------------------------------------------------------
Step "1. Python"
$pyExe = $null; $pyPre = @()
$cands = @(@("py", "-3.12"), @("py", "-3.13"), @("py", "-3.11"), @("python"))
foreach ($c in $cands) {
  try {
    $exeName = $c[0]; $pre = @(); if ($c.Count -gt 1) { $pre = @($c[1..($c.Count - 1)]) }
    $v = & $exeName @pre --version 2>&1
    if ("$v" -match "Python 3\.(11|12|13)") { $pyExe = $exeName; $pyPre = $pre; Say "  using: $($c -join ' ') ($v)"; break }
  } catch { }
}
if (-not $pyExe) { Bad "Python 3.11-3.13 was not found. Install Python 3.12 from python.org (tick 'Add python.exe to PATH'), then run this again."; exit 1 }
function PyRun { & $pyExe @pyPre @args }

# ---- 2. Virtual environment and packages --------------------------------------
Step "2. Packages (first run takes a few minutes)"
$venv = Join-Path $root ".venv-test"
if (-not (Test-Path "$venv\Scripts\python.exe")) { PyRun -m venv $venv }
$vp = "$venv\Scripts\python.exe"
& $vp -m pip install --upgrade pip *>&1 | Out-Null
& $vp -m pip install -r requirements-dev.txt *>&1 | Tee-Object -FilePath "$rep\pip.log" | Select-Object -Last 3
if ($LASTEXITCODE -ne 0) { Bad "pip install failed (see reports-local\pip.log). If a download is blocked, turn your VPN on and run again."; exit 1 }
Ok "packages installed"

# ---- 3. Deno (JavaScript runtime used by yt-dlp for YouTube) --------------------
Step "3. Deno"
if (-not (Test-Path "bin\deno.exe")) {
  try {
    Invoke-WebRequest "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip" -OutFile "deno.zip"
    Expand-Archive deno.zip -DestinationPath bin -Force
    Remove-Item deno.zip
  } catch { Bad "Could not download Deno (turn the VPN on and run again): $_" }
}
if (Test-Path "bin\deno.exe") { Ok "deno: $(& bin\deno.exe --version | Select-Object -First 1)" }

# ---- 4. Unit tests --------------------------------------------------------------
Step "4. Unit tests"
& $vp -m pytest -q 2>&1 | Tee-Object -FilePath "$rep\pytest.log" | Select-Object -Last 4
if ($LASTEXITCODE -ne 0) {
  Say "  re-running only the failed tests once"
  & $vp -m pytest -q --lf 2>&1 | Tee-Object -FilePath "$rep\pytest-retry.log" | Select-Object -Last 4
}
if ($LASTEXITCODE -eq 0) { Ok "unit tests" } else { Bad "unit tests (see reports-local\pytest.log)" }

if ($SkipBuild) { Say "`n(build skipped)" }
else {
  # ---- 5. Build -----------------------------------------------------------------
  Step "5. Build the program (PyInstaller, a few minutes)"
  & $vp -m PyInstaller --noconfirm zimo_scribe.spec *>&1 | Tee-Object -FilePath "$rep\build.log" | Select-Object -Last 3
  $exe = Join-Path $root "dist\ZimoScribe\ZimoScribe.exe"
  if (Test-Path $exe) { Ok "built dist\ZimoScribe\ZimoScribe.exe" } else { Bad "build failed (see reports-local\build.log)"; }

  if (Test-Path $exe) {
    # ---- 6. Self-test ------------------------------------------------------------
    Step "6. Self-test of the built program"
    try {
      $code = Run-Timed $exe "--selftest" 300
      if (Test-Path "$env:TEMP\zimo-scribe-selftest.txt") { Copy-Item "$env:TEMP\zimo-scribe-selftest.txt" "$rep\selftest-report.txt" -Force }
      if ($code -eq 0) { Ok "self-test" } else { Bad "self-test exit code $code (see reports-local\selftest-report.txt)" }
    } catch { Bad "self-test: $_" }

    # ---- 7. End-to-end ----------------------------------------------------------
    if ($E2E) {
      Step "7. Real end-to-end test (downloads the speech model the first time, can take 10-30 minutes)"
      if ($Urls) { $env:ZIMO_SCRIBE_E2E_URLS = $Urls }
      $env:ZIMO_SCRIBE_E2E_REPORT_DIR = $rep
      if ($AskGeminiKey) {
        $sec = Read-Host "Paste your Gemini API key (or press Enter to skip the AI tests)" -AsSecureString
        $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
        if ($plain) { $env:ZIMO_SCRIBE_E2E_GEMINI_KEY = $plain }
      }
      try {
        $code = Run-Timed $exe "--e2e" 2100
        if (Test-Path "$env:TEMP\zimo-scribe-e2e.txt") { Copy-Item "$env:TEMP\zimo-scribe-e2e.txt" "$rep\e2e-report.txt" -Force; Get-Content "$rep\e2e-report.txt" | Select-Object -Last 40 }
        if ($code -eq 0) { Ok "end-to-end" } else { Bad "end-to-end exit code $code (see reports-local\e2e-report.txt)" }
      } catch { Bad "end-to-end: $_" }
      Remove-Item Env:\ZIMO_SCRIBE_E2E_GEMINI_KEY -ErrorAction SilentlyContinue
    } else { Say "`n(end-to-end skipped - add -E2E to run it)" }

    # ---- 8. Installer -----------------------------------------------------------
    if ($Installer) {
      Step "8. Installer (Inno Setup 6)"
      $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
      if (-not (Test-Path $iscc)) { Bad "Inno Setup 6 is not installed (free: jrsoftware.org/isdl.php)" }
      else {
        $ver = (& $vp -c "from zimo_scribe.version import __version__; print(__version__)").Trim()
        & $iscc "/DAppVersion=$ver" installer\zimo_scribe.iss *>&1 | Tee-Object -FilePath "$rep\installer.log" | Select-Object -Last 3
        $setup = Get-ChildItem -Path . -Recurse -Filter "ZimoScribe-Setup*.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($setup) { Ok "installer: $($setup.FullName)" } else { Bad "installer was not produced (see reports-local\installer.log)" }
      }
    }
  }
}

# ---- verdict ------------------------------------------------------------------------
Step "RESULT"
if ($script:failed.Count -eq 0) { Say "  ALL PASSED" } else { Say "  $($script:failed.Count) problem(s):"; $script:failed | ForEach-Object { Say "   - $_" } }
Say "`nReports folder: $rep"
Say "Send me reports-local\SUMMARY.txt (and e2e-report.txt) if anything failed."
if ($script:failed.Count -gt 0) { exit 1 }
