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

`browser-fleet.mjs` (missão 05) é portável: usa `FRONTEND_URL` (padrão 5175), `FLEET_FIXTURE` (padrão `../backups/browser-fixture.mp4`, gerado por `scripts/create_demo_video.py`), `CHROME_PATH` opcional e `SCREENSHOT_DIR` opcional; usa apenas o provedor demo. `browser-mission03.mjs` também aceita `FRONTEND_URL`/`FLEET_FIXTURE`. Execute ambos contra API isolada (ex.: porta 8011 com `DATABASE_URL`/`UPLOAD_DIR` temporários). Roteiro manual completo: `docs/roteiro-testes-frota.md`.
