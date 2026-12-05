# Testes e validação

Da raiz, em PowerShell, após instalar dependências:

```powershell
.\.venv\Scripts\python -m pytest backend\tests -q
cd frontend
npm run build
```

Na missão 05, 16 testes passaram (14 da missão 03 e 2 da frota: rota desenhada, separação por origem, conteúdo sintético, eventos e `Range`). Incluem contratos, upload, separação de origens, prioridade, status, histórico, datas, geoprocessamento, EXIF, geocodificação simulada, vídeo, retirada de áudio e falha parcial. O cliente HTTP do Grok é simulado no teste automatizado; a chamada real de um frame sintético é documentada em `evaluation.md`. Duas bibliotecas emitiram avisos de depreciação. Não trate um teste com dados sintéticos como precisão medida.

Os scripts `frontend/browser-*.mjs` são smoke tests com Chrome em `C:/Program Files/Google/Chrome/Application/chrome.exe`, portas de desenvolvimento e fixtures específicos da máquina original. `browser-mission02.mjs` pressupõe uma ocorrência real previamente existente e **não é portável para clone limpo**. `browser-mission03.mjs` usa API 8011, frontend 5175 e arquivo `backups/browser-fixture.mp4`, gerado localmente e não distribuído. Adaptar caminhos/fixtures, criar vídeo sintético local e executar com banco e uploads isolados antes de usá-los. Não execute esses scripts contra banco operacional. Não é necessário chamar Grok para executar testes ou build.

Para uma migração limpa em SQLite temporário, configure `DATABASE_URL` para caminho novo e execute `.\.venv\Scripts\python -m alembic -c backend\alembic.ini upgrade head`. Nunca use esse procedimento para sobrescrever um banco existente. Documente regressões e dados indisponíveis antes de publicar.

`browser-fleet.mjs` e `browser-mission03.mjs` são mantidos como testes históricos, mas dependem de menus e seletores retirados da experiência principal na missão 08; não são aceitação para a interface atual. Os contratos da frota e do provedor demonstrativo continuam cobertos em Pytest. Use os testes atuais em `frontend/tests/` contra servidores isolados.
# Teste isolado da coleta e navegação

O teste `frontend/tests/collector-smoke.cjs` usa câmera e GPS simulados pelo Chrome, cria sua própria sessão e não chama o Grok. Execute apenas com serviços de teste isolados, pois ele grava capturas e encerra a sessão. A partir da raiz, escolha um diretório novo no temporário do usuário e inicie três terminais PowerShell:

`node tests/collector-ui.cjs` e `node tests/dashboard-map.cjs`, com o frontend isolado na porta 5175, interceptam a API com cenários sintéticos e verificam estados, filtros, sessões, seleção, confirmação, mapa e navegação. Os testes Pytest de triagem usam imagens controladas e verificam os limites configuráveis sem acessar imagens reais. `backend/tests/test_transfer.py` verifica exportação/importação com bancos e mídias sintéticos, adaptação de caminhos e remoção de credenciais de pareamento.

```powershell
# Terminal 1: backend isolado
$env:COLLECTOR_TEST_DIR = (Join-Path $env:TEMP 'salvador-coleta-teste').Replace('\','/')
New-Item -ItemType Directory -Force $env:COLLECTOR_TEST_DIR | Out-Null
$env:DATABASE_URL = "sqlite:///$env:COLLECTOR_TEST_DIR/test.db"
$env:UPLOAD_DIR = "$env:COLLECTOR_TEST_DIR/uploads"
$env:COLLECTOR_DIR = "$env:COLLECTOR_TEST_DIR/collector"
$env:COLLECTOR_ADMIN_ORIGINS = 'http://127.0.0.1:5175'
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8011
```

```powershell
# Terminal 2: receptor isolado
$env:COLLECTOR_DIR = (Join-Path $env:TEMP 'salvador-coleta-teste/collector').Replace('\','/')
.\.venv\Scripts\python -m uvicorn app.collector_public:app --app-dir backend --host 127.0.0.1 --port 8012 --no-access-log
```

```powershell
# Terminal 3: frontend isolado
cd frontend
$env:VITE_BACKEND = 'http://127.0.0.1:8011'
npm run dev -- --host 127.0.0.1 --port 5175 --strictPort --bypass-lock
```

Em outro terminal, em `frontend`, configure `CHROME_PATH` para o Chrome instalado, se o navegador do Playwright não estiver instalado, e execute `node tests/collector-smoke.cjs`. O teste não valida um smartphone físico ou Cloudflare Access. Finalize somente os três processos de teste; não apague banco ou uploads operacionais.


## Verifica??o da miss?o 08

Em 05/12/2026, na c?pia local de `main`, `python -m pytest backend/tests -q` passou com 30 testes (dois avisos de deprecia??o de depend?ncias), e `npm run build` passou. Em servidores isolados com bancos/m?dias tempor?rios, passaram `collector-ui.cjs`, `dashboard-map.cjs` e `collector-smoke.cjs`: galeria, resultados, sele??o/revis?o em lote, sess?es, mapa, distin??o de bancada, navega??o e captura simulada de c?mera/GPS com falha de rede e encerramento. Nenhum deles chamou o Grok.

A prepara??o foi exercitada em diret?rio Windows limpo com `.env` novo e existente, portas alternativas e Cloudflare `cloudflared` assinado; proxy, URL e QR din?micos e isolamento do t?nel foram conferidos. A transfer?ncia foi testada somente com bancos e imagens sint?ticos. N?o foi exportado dado operacional real; a equipe precisa revisar e autorizar privadamente todos os arquivos antes de usar `transfer_data.py`.
