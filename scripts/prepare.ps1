$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
foreach ($tool in @('git','python','node','npm')) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "Ferramenta ausente: $tool. Instale-a e tente novamente." }
}
git --version
python --version
node --version
npm --version
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) { python -m venv .venv; if ($LASTEXITCODE -ne 0) { throw 'Falha ao criar ambiente Python.' } }
& '.\.venv\Scripts\python.exe' -m pip install -r backend\requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependências Python.' }
Push-Location frontend
try { npm ci; if ($LASTEXITCODE -ne 0) { throw 'Falha ao instalar dependências frontend.' } } finally { Pop-Location }
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env'; Write-Host 'Arquivo .env criado a partir do exemplo.' }
else { Write-Host 'Arquivo .env existente preservado.' }
Write-Host 'Configure XAI_API_KEY no arquivo .env local, sem compartilhá-lo ou enviá-lo ao Git.'
Write-Host 'Depois execute: .\scripts\start.ps1'
