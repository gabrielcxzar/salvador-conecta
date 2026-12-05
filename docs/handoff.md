# Transferência para a próxima equipe ou IA

Leia `AGENTS.md` primeiro. Esta baseline representa o estado observado até a missão 03; consulte `git status --short --branch`, `git log -1 --format='%H %s'`, `git remote -v` e `git ls-remote origin refs/heads/main` para identificar o commit local e remoto mais recentes. A branch pretendida é `main`. Não registre neste arquivo o hash do commit que o contém: isso criaria referência circular.

## Trabalho em andamento — missão 05 (frota)

Branch `feat/fleet-monitoring-ux` (não mesclada; comunicar a equipe antes do merge na `main`). Objetivo: formulário de vídeo simplificado, trajeto desenhado no mapa em vez de coordenadas/JSON, separação de vídeos reais/sintéticos e demo/real, sincronização vídeo–mapa–evidência–evento com salto ao instante e central de monitoramento mais clara. Progresso por etapa em `docs/progress.md` (seção Missão 05); contrato em `docs/contracts.md` (`POST/GET /videos`). Etapas: 1 backend/contrato; 2 formulário e seletor de trajeto; 3 central sincronizada; 4 teste de navegador e documentação. Etapas 1–4 concluídas em commits locais (ver `docs/progress.md`); o push retornou 403 por falta de permissão da conta usada, então confirme com `git ls-remote origin` se a branch já foi publicada. Código novo em `frontend/src/fleet/` (`shared.ts`, `RoutePicker.tsx`, `UploadPanel.tsx`, `Monitor.tsx`, `fleet.css`) e `Fleet.tsx` como contêiner. Roteiro manual em `docs/roteiro-testes-frota.md`. Pendências: validar com vídeo urbano autorizado e Grok (custo), importar trilha GPX com horários reais, ajuste do trajeto às vias e avisos de hooks em `Fleet.tsx`.

## Estado e funcionamento

- Dashboard React/Leaflet; imagem JPEG/PNG com EXIF local, busca de endereço, mapa ou GPS autorizado, provedor demo ou Grok, JSON estruturado e evidências persistidas.
- FastAPI/SQLAlchemy/Pydantic, SQLite local, Alembic, provedor de visão substituível e regras determinísticas de deduplicação e prioridade social v2; versão v1 permanece configurável.
- MP4 amostrado por OpenCV; FFmpeg remove áudio; frames individuais passam pelo provedor; falhas parciais, progresso e reprodução da frota com rota simulada ou informada.
- Histórico e status, verificação humana, indicadores de custo estimado, mapa e camadas OSM/IBGE, serviços próximos para posição confirmada, comparação de fatores e rótulos de dados ausentes.
- Fontes brutas e dados operacionais não são distribuídos. Um clone novo começa sem banco, uploads e camadas reais; o seed opcional gera somente cenário sintético. Consulte `docs/data-sources.md`.

## Evidência de validação e limites

Na missão 03, 14 testes Pytest passaram; o build de frontend passou; Playwright testou preservação de formulário, modais, EXIF ausente, localização por mapa/endereço/dispositivo, upload demo e vídeo demo. Uma chamada real do Grok analisou um frame sintético sem detecção e com JSON válido. A equipe relatou resultados em quatro imagens; veja `docs/evaluation.md`. Não há medição estatística de precisão nem validação de vídeo urbano real autorizado. Nenhuma chamada paga deve ser repetida apenas para reproduzir a documentação.

Parcial ou pendente: anonimização automática e sua validação; geocodificação com controle global distribuído; confiabilidade e calibração de modelos; seleção adaptativa de frames; GPS efetivamente sincronizado; cobertura/pontos cegos; importação repetível dependente de fontes externas; método de vulnerabilidade real validado; testes PostgreSQL; autenticação, autorização, retenção e infraestrutura de produção; integração institucional.

## Onde trabalhar

| Tema | Caminhos |
|---|---|
| Interface e mapa | `frontend/src/App.tsx`, `AnalysisModal.tsx`, `Fleet.tsx`, `GeoLayers.tsx`, `ContextDetails.tsx` |
| API e persistência | `backend/app/main.py`, `models.py`, `db.py`, `backend/migrations/` |
| IA, vídeo e regras | `backend/app/vision.py`, `video.py`, `location.py`, `rules.py` |
| Contratos e políticas | `docs/contracts.md`, `architecture.md`, `privacy-and-security.md` |
| Importação e demo | `scripts/import_*.py`, `scripts/seed_demo.py`, `data/geo/metadata.md` |
| Testes | `backend/tests/test_mvp.py`, `frontend/browser-mission03.mjs`, `docs/testing.md` |

Dependências estão em `backend/requirements.txt` e `frontend/package-lock.json`. Variáveis disponíveis: `DATABASE_URL`, `VISION_PROVIDER`, `XAI_API_KEY`, `XAI_MODEL`, `UPLOAD_DIR`, `PRIORITY_VERSION`, `DEDUP_METERS`, `DEDUP_DAYS`, `GEOCODER_URL`; frontend pode usar `VITE_BACKEND` para o proxy local. Veja `.env.example`; não peça nem registre valores de segredos em chat ou repositório.

Comandos de instalação e inicialização estão no `README.md`; testes e isolamento em `docs/testing.md`. As portas padrão são frontend 5173 e API 8000; se ocupadas, usar portas alternativas explicitamente. Verifique os processos antes de encerrá-los. Não reinicialize nem execute seed no banco da equipe: o seed apaga dados demo e pode falhar se houver referências de vídeos. Faça backup consistente de SQLite antes de qualquer mudança de esquema; uploads e backups locais não são recuperáveis pelo GitHub.

## Próxima missão recomendada

Preparar e ensaiar o fluxo de apresentação com vídeo urbano legítimo, consentido e revisado, mantendo uma demonstração pronta para falhas de rede. Comparar duas situações com fatores e fontes explícitas, sem usar avaliações incompletas como ranking definitivo. Confirmar custo, tempo, detecções e limitações de uma execução real permitida. Aceitação: vídeo reproduzido e processado com amostragem visível; nenhum dado pessoal enviado sem proteção verificada; rota corretamente rotulada; evidência e sugestão revisáveis; fatores explicados; backend e frontend testados; roteiro de contingência ensaiado.

Não refaça o projeto, a interface, o provedor, a base territorial ou o modelo de dados apenas para começar uma sessão. Não altere sem justificativa a separação demo/real, a exigência de revisão humana, a regra de dados ausentes ou o princípio de localização aproximada. Preserve dados e comunique qualquer bloqueio; avance autonomamente em tarefas autorizadas e atualize a documentação e o Git conforme `AGENTS.md`.
# Coleta mobile — continuidade

A central permite abrir ocorrências geradas a partir do resultado; ao voltar para a visão geral, a lista é atualizada. A navegação mantém os módulos montados para preservar formulários e sessões. O teste de navegador reproduzível está em `frontend/tests/collector-smoke.cjs`; consulte `docs/testing.md` antes de executá-lo.

Teste no dispositivo físico: pareamento e recebimento de dez capturas com GPS pelo túnel público, seguidos de encerramento da sessão. As imagens reais ficaram aguardando revisão; não houve nova chamada paga ao Grok. A aprovação e o pipeline foram testados com provedor substituído em ambiente isolado. Testes em movimento, precisão de GPS e processamento real de imagens coletadas permanecem pendentes.

Atualização posterior: duas sessões acumularam 20 capturas reais; três imagens foram efetivamente analisadas pelo Grok em outra ocasião e retornaram avaliação insuficiente com JSON válido. Veja `docs/progress.md`; detecção positiva em captura embarcada permanece pendente. A galeria agrupa por sessão e distingue resultado insuficiente de ausência de problemas.

Branch `feat/mobile-collector`; obtenha o commit exato com `git rev-parse HEAD`. O receptor independente é `backend/app/collector_public.py`, armazenamento em `collector_store.py`, administração local em `collector_admin.py`, página do celular em `collector_web/` e painel em `frontend/src/CollectorPanel.tsx`. Os contratos e limites estão em `docs/contracts.md`. O diretório privado `collector_data/` não é versionado: preserve-o, assim como `.env`, banco principal e uploads. Não execute seed. Leia as instruções de inicialização no README. Por decisão da equipe, o Quick Tunnel é público e temporário; o pareamento limitado e o token protegem o envio. Verifique que rotas administrativas não estão expostas e encerre o túnel quando não usado. Testar em aparelho físico, com GPS real e revisão humana, sem chamadas pagas não autorizadas. A localização pertence à câmera e não comprova a posição do problema. Reaproveite o pipeline Grok existente; não crie fallback simulado.
