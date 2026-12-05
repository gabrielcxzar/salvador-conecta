param([int]$BackendPort=8002,[int]$FrontendPort=5174,[int]$CollectorPort=8003,[switch]$TunnelOnly)
# -TunnelOnly: gera somente um novo Quick Tunnel para o coletor já em execução (serviços locais precisam estar ativos).
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$vite = Join-Path $projectRoot 'frontend\node_modules\vite\bin\vite.js'
$runtime = Join-Path $projectRoot '.tools\runtime'
$cloud = Join-Path $projectRoot '.tools\cloudflared.exe'
foreach ($item in @($python,$vite,(Join-Path $projectRoot '.env'))) { if (-not (Test-Path -LiteralPath $item)) { throw 'Dependências ou .env ausentes. Execute scripts\prepare.ps1.' } }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Node.js não encontrado.' }
New-Item -ItemType Directory -Force -Path $runtime | Out-Null
if (-not (Test-Path -LiteralPath $cloud)) {
    $download = Join-Path $runtime 'cloudflared-download.exe'
    if (Test-Path -LiteralPath $download) { throw 'Arquivo temporário de download já existe; inspecione-o antes de continuar.' }
    Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile $download
    $signature = Get-AuthenticodeSignature -LiteralPath $download
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Cloudflare') { throw 'Assinatura do cloudflared não foi validada; instalação interrompida.' }
    Move-Item -LiteralPath $download -Destination $cloud
}
$signature = Get-AuthenticodeSignature -LiteralPath $cloud
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'Cloudflare') { throw 'Assinatura do cloudflared instalado inválida.' }
foreach ($port in @($BackendPort,$CollectorPort,$FrontendPort)) {
    $listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($TunnelOnly -and -not $listening) { throw "Porta $port sem serviço. Inicie os serviços com scripts\start.ps1 sem -TunnelOnly." }
    if (-not $TunnelOnly -and $listening) { throw "Porta $port ocupada. Identifique o processo e encerre somente uma instância autorizada antes de iniciar." }
}
$collectorDir = & $python -c "from dotenv import dotenv_values; print(dotenv_values('.env').get('COLLECTOR_DIR') or './collector_data')"
if ($LASTEXITCODE -ne 0 -or -not $collectorDir) { throw 'Não foi possível determinar COLLECTOR_DIR.' }
$env:COLLECTOR_DIR = $collectorDir
$env:VITE_BACKEND = "http://127.0.0.1:$BackendPort"
$env:COLLECTOR_ADMIN_ORIGINS = "http://127.0.0.1:$FrontendPort,http://localhost:$FrontendPort"
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
function Start-ServiceLocal($exe,$argList,$workDir,$name) {
    Start-Process -FilePath $exe -ArgumentList $argList -WorkingDirectory $workDir -WindowStyle Hidden -RedirectStandardOutput (Join-Path $runtime "$stamp-$name.out.log") -RedirectStandardError (Join-Path $runtime "$stamp-$name.err.log") -PassThru
}
function Wait-Local($url,$name,[int]$attempts=30) {
    for ($i=0; $i -lt $attempts; $i++) {
        try { $r=Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { return } } catch {}
        Start-Sleep -Seconds 1
    }
    throw "Serviço $name não respondeu. Consulte os logs em .tools\runtime."
}
if (-not $TunnelOnly) {
$backend = Start-ServiceLocal $python "-m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port $BackendPort" $projectRoot 'backend'
$collector = Start-ServiceLocal $python "-m uvicorn app.collector_public:app --app-dir backend --host 127.0.0.1 --port $CollectorPort --no-access-log" $projectRoot 'collector'
$node = (Get-Command node).Source
$viteArgs = '"' + $vite + "`" --host 127.0.0.1 --port $FrontendPort --strictPort"
$frontend = Start-ServiceLocal $node $viteArgs (Join-Path $projectRoot 'frontend') 'frontend'
}
Wait-Local "http://127.0.0.1:$BackendPort/api/v1/health" 'backend'
Wait-Local "http://127.0.0.1:$CollectorPort/" 'coletor'
Wait-Local "http://127.0.0.1:$FrontendPort/" 'frontend'
$tunnel = Start-ServiceLocal $cloud "tunnel --url http://127.0.0.1:$CollectorPort --no-autoupdate" $projectRoot 'tunnel'
$tunnelLog = Join-Path $runtime "$stamp-tunnel.err.log"
$publicUrl = $null
for ($i=0; $i -lt 45; $i++) {
    if (Test-Path -LiteralPath $tunnelLog) { $content=Get-Content -LiteralPath $tunnelLog -Raw -ErrorAction SilentlyContinue; if ($content -match 'https://[a-z0-9-]+\.trycloudflare\.com') { $publicUrl=$Matches[0]; break } }
    if ($tunnel.HasExited) { break }
    Start-Sleep -Seconds 1
}
if (-not $publicUrl) { Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue; throw 'Túnel não foi criado. Consulte o log; os serviços locais continuam disponíveis.' }
try {
    # O DNS de um Quick Tunnel novo pode levar mais de um minuto para propagar (observado: ~80 s).
    Wait-Local "$publicUrl/" 'túnel' 120
    try { Invoke-WebRequest -Uri "$publicUrl/heartbeat" -Method Post -Body @{session_id='invalid'} -UseBasicParsing -TimeoutSec 10 | Out-Null; throw 'Receptor aceitou requisição sem credencial.' }
    catch { if (-not $_.Exception.Response -or [int]$_.Exception.Response.StatusCode -ne 401) { throw } }
    try { Invoke-WebRequest -Uri "$publicUrl/api/v1/collector/state" -UseBasicParsing -TimeoutSec 10 | Out-Null; throw 'Administração exposta pelo túnel.' }
    catch { if (-not $_.Exception.Response -or [int]$_.Exception.Response.StatusCode -ne 404) { throw } }
} catch { Stop-Process -Id $tunnel.Id -ErrorAction SilentlyContinue; throw }
$collectorPath = if ([IO.Path]::IsPathRooted($collectorDir)) { [IO.Path]::GetFullPath($collectorDir) } else { [IO.Path]::GetFullPath((Join-Path $projectRoot $collectorDir)) }
New-Item -ItemType Directory -Force -Path $collectorPath | Out-Null
Set-Content -LiteralPath (Join-Path $collectorPath 'public_url.txt') -Value $publicUrl -Encoding ascii
Write-Host "Frontend: http://127.0.0.1:$FrontendPort"
Write-Host "API: http://127.0.0.1:$BackendPort/docs"
Write-Host "Coletor HTTPS: $publicUrl"
if ($TunnelOnly) { Write-Host "Novo túnel: processo $($tunnel.Id). Encerre o túnel anterior, se ainda estiver ativo." }
else { Write-Host "Processos locais: backend $($backend.Id), frontend $($frontend.Id), coletor $($collector.Id), túnel $($tunnel.Id)." }
Write-Host 'Na central, abra Coleta embarcada e gere o pareamento. Encerre o túnel quando não estiver em uso.'
