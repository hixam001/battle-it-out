# Windows entry point for run-dev.sh. The platform needs Linux (file locks and the bubblewrap
# sandbox), so this runs the Linux script inside WSL2. Lives on the `dev` branch only.
#
#   powershell -ExecutionPolicy Bypass -File .\run-dev.ps1 setup
#   powershell -ExecutionPolicy Bypass -File .\run-dev.ps1 admin
#   powershell -ExecutionPolicy Bypass -File .\run-dev.ps1
#
# It takes the same commands as run-dev.sh; run it with `help` to list them.
#
# One-time setup:
#   1. In PowerShell as administrator:  wsl --install -d Ubuntu-24.04
#   2. Inside Ubuntu:
#        sudo apt update
#        sudo apt install -y postgresql bubblewrap openjdk-21-jdk-headless python3 git
#      then install uv (https://docs.astral.sh/uv/) and Node 22 (https://nodejs.org or nvm).
#   3. Clone the repository inside Ubuntu (for example ~/battle-it-out), not on C:, and check out `dev`.
#      Open it from Windows at \\wsl.localhost\Ubuntu-24.04\home\<you>\battle-it-out
#
# The website is then at http://localhost:5173 in your Windows browser.

if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    Write-Host 'WSL2 is not installed. In PowerShell as administrator: wsl --install -d Ubuntu-24.04'
    exit 1
}

if ($PSScriptRoot -match '^\\\\wsl(\$|\.localhost)\\([^\\]+)(\\.*)$') {
    $location = @('-d', $Matches[2], '--cd', ($Matches[3] -replace '\\', '/'))
} else {
    Write-Warning 'This clone is on a Windows drive: it will be slow and Windows line endings can break it. Clone inside WSL instead.'
    $location = @('--cd', $PSScriptRoot)
}

& wsl.exe @location bash ./run-dev.sh @args
exit $LASTEXITCODE
