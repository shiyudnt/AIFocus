$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Push-Location frontend
try {
    npm run build
} finally {
    Pop-Location
}

python -m PyInstaller --noconfirm --clean AI_Focus_Assistant.spec
Write-Host "Built: $PSScriptRoot\dist\AI Focus Assistant.exe"
