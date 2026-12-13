# Build the standalone exe (Nuitka) and the installer (Inno Setup).
#
# Usage:  powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1
# Needs:  pip install -r requirements.txt -r requirements-build.txt, Inno Setup 6.
# Output: dist_nuitka\tray.dist\SwarLekh.exe, installer_output\SwarLekh-Setup.exe
#         (both ignored by git). Takes a few minutes. Installs nothing.
#
# The installer compile is retried once: it has failed with "EndUpdateResource
# failed (110)", most likely antivirus holding the fresh output file.

Set-Location (Split-Path -Parent $PSScriptRoot)

python -m nuitka --standalone --zig --enable-plugin=tk-inter --windows-console-mode=disable `
    --windows-icon-from-ico=assets/swarlekh_icon.ico --include-module=keyring.backends.Windows `
    --output-dir=dist_nuitka --output-filename=SwarLekh.exe --assume-yes-for-downloads tray.py
if ($LASTEXITCODE -ne 0) { throw "Nuitka build failed ($LASTEXITCODE)" }

# Nothing personal or secret may end up in a published installer.
python tools/scan_build.py dist_nuitka/tray.dist
if ($LASTEXITCODE -ne 0) { throw "Build contains a key or the user name; installer not made" }

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "ISCC.exe not found; install Inno Setup 6" }

& $iscc installer.iss
if ($LASTEXITCODE -ne 0) {
    Start-Sleep -Seconds 5
    & $iscc installer.iss
}
if ($LASTEXITCODE -ne 0) { throw "Installer compile failed ($LASTEXITCODE)" }
