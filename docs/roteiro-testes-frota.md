# Roteiro de testes — Monitoramento da Frota (missão 05)

Roteiro para validar, do zero, o envio de vídeos, o trajeto desenhado no mapa, a separação entre simulação e análise real e a sincronização entre vídeo, mapa, evidências e eventos. Siga na ordem. Marque cada item e anote divergências na tabela do final.

> Use **sempre banco e uploads isolados**. Não use o banco da equipe. As partes A–G não fazem chamadas pagas; a parte H usa o Grok e tem custo.

## 0. Preparação (uma vez)

Na raiz do clone, em PowerShell:

```powershell
git checkout feat/fleet-monitoring-ux
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env   # se ainda não existir; edite DATABASE_URL para um banco novo, ex.: sqlite:///./salvador-dev.db
cd frontend; npm ci; cd ..
.\.venv\Scripts\python scripts\create_demo_video.py   # gera backups\browser-fixture.mp4 (6 s, sintético, sem áudio)
```

- [ ] `backups\browser-fixture.mp4` existe e mostra a faixa “SIMULACAO SINTETICA - NAO E VIDEO REAL”.
- [ ] Opcional: dados demo para o painel. Somente em banco **novo**, porque o script recria registros demo: `.\.venv\Scripts\python scripts\seed_demo.py`.

## 1. Testes automatizados

```powershell
.\.venv\Scripts\python -m pytest backend\tests -q      # esperado: 16 passed
cd frontend; npm run build; cd ..                       # esperado: build sem erros
```

Testes de navegador: exigem Chrome e servidores isolados. Em dois terminais:

```powershell
# Terminal 1 — API isolada (banco e uploads temporários)
$env:DATABASE_URL='sqlite:///./backups/e2e.db'; $env:UPLOAD_DIR='./backups/e2e-uploads'
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8011
# Terminal 2 — frontend apontando para a API isolada
cd frontend; $env:VITE_BACKEND='http://127.0.0.1:8011'; npx vite --host 127.0.0.1 --port 5175 --strictPort
# Terminal 3
cd frontend; node browser-fleet.mjs; node browser-mission03.mjs
```

- [ ] `browser-fleet.mjs` imprime “Playwright frota: … OK”.
- [ ] `browser-mission03.mjs` imprime “Playwright: modais, … frota OK”.

## 2. Subir o sistema para teste manual

```powershell
# Terminal 1
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# Terminal 2
cd frontend; npm run dev -- --host 127.0.0.1 --port 5173
```

Abra http://127.0.0.1:5173. Se as portas estiverem ocupadas, siga o README (portas alternativas).

## A. Envio simulado com trajeto desenhado (caminho principal)

1. No menu, clique em **Monitoramento da Frota**. No topo, deixe **Simulação** selecionado.
2. Clique em **Novo envio**.
3. **Passo 1 — Vídeo:** escolha `backups\browser-fixture.mp4`.
   - [ ] Aparecem nome, tamanho, “6.0 s · 640×360” e uma prévia do vídeo (sem som).
4. Em “O que este vídeo contém?”, marque **Sintético ou encenado**.
5. **Passo 2 — Trajeto:** com “Desenhar trajeto” ativo, opcionalmente busque um endereço (ex.: “Avenida Sete de Setembro”) e clique em **Buscar**, depois no resultado.
   - [ ] O mapa centraliza no endereço. A busca só acontece ao clicar; não há autocomplete.
6. Clique no mapa no ponto inicial e depois em 2 a 4 pontos seguintes, seguindo a rua.
   - [ ] Início verde-escuro, fim azul-escuro, linha ligando os pontos; o resumo mostra pontos, distância e velocidade implícita.
   - [ ] **Desfazer** remove o último ponto; **Limpar** remove todos.
   - [ ] Num trajeto muito longo para 6 s, aparece o alerta de velocidade implícita alta.
7. **Passo 3 — Análise:** mantenha **Simulação**. Em “Cenário simulado”, escolha **Duas detecções por frame**.
8. Abra **Opções avançadas**: intervalo `2`, máximo de frames `3`.
   - [ ] O resumo indica “Serão analisados 3 frames, um a cada 2 s”.
   - [ ] Em “Finalidade”, **Operacional** aparece desabilitado (conteúdo sintético).
9. Clique em **Enviar e processar**.
   - [ ] O painel fecha, a sessão nova aparece no topo da lista “Sessões simuladas” e a central abre nela (nunca a sessão anterior).
   - [ ] “Frames processados” chega a **3 / 3** e o status fica **Concluído**.

## B. Central de monitoramento — sincronização

Com a sessão do item A aberta:

1. Rótulos no topo da central:
   - [ ] **Análise simulada**, **Conteúdo sintético**, **Trajeto desenhado · não verificado**, **Teste**, **Concluído**.
   - [ ] A nota informa que é reprodução, não ao vivo, que os tempos foram estimados pela distância e que a posição é da câmera.
2. Linha do tempo abaixo do vídeo:
   - [ ] Três marcadores (0:00, 0:02, 0:04) coloridos pela categoria, com legenda (detecção, sem detecção, falha).
   - [ ] Clicar em qualquer ponto da barra move o vídeo e o marcador da câmera no mapa.
3. Lista **Eventos de detecção** (6 eventos):
   - [ ] Cada cartão mostra miniatura do frame, categoria, horário, severidade, confiança qualitativa, status da ocorrência e “pontuação parcial”.
   - [ ] Clique no 3º cartão (0:02.0). O vídeo pausa em 0:02.0, o contador mostra “0:02.0 / 0:06.0”, o painel à direita mostra “EVENTO EM 0:02.0” com a imagem do frame e o mapa destaca o marcador do evento.
   - [ ] Sobre o vídeo aparece “Frame amostrado em 0:02.0 · 2 detecções”. O provedor demo não informa caixa delimitadora; com Grok, quando houver `bbox`, a caixa é desenhada sobre o vídeo e a evidência.
4. **Próximo evento** e **Evento anterior**:
   - [ ] Percorrem os 6 eventos em ordem, sincronizando vídeo, mapa e painel, inclusive com cliques rápidos.
5. Mapa:
   - [ ] Rota completa em verde-claro; trecho percorrido em verde-escuro, que avança com o vídeo em reprodução.
   - [ ] Clicar num marcador de evento no mapa seleciona o evento e leva o vídeo ao instante.
   - [ ] **Seguir câmera** mantém o mapa centrado na câmera durante a reprodução.
6. Indicadores: frames, eventos, falhas parciais, evidências consolidadas e tokens/custo (“não se aplica” na simulação).
7. **Detalhes por frame**: abra a seção e clique num horário.
   - [ ] O vídeo vai ao instante; latência, tokens e status do JSON aparecem por frame.

## C. Da evidência à ocorrência (priorização social preservada)

1. Selecione um evento e clique em **Abrir ocorrência no painel**.
   - [ ] Abre a Visão geral com o drawer “DETALHES DA OCORRÊNCIA” dessa ocorrência, já no modo correto (Simulação).
   - [ ] A evidência mostra “frame X s”, as datas de captura, envio e processamento, e a finalidade “Teste”.
   - [ ] “Por que esta prioridade?” mostra pontuação parcial e fatores ausentes. Não deve haver comparação direta com avaliações completas.
2. Volte à frota. Eventos do mesmo vídeo próximos na rota podem mostrar **Possível duplicidade · revisar**; a confirmação acontece no drawer, por decisão humana.

## D. Rota simulada (sem trajeto)

1. **Novo envio** → mesmo vídeo → **Sintético ou encenado** → no Passo 2, clique em **Sem trajeto · rota simulada** → um clique no mapa.
   - [ ] Um clique novo substitui o ponto (sempre 1 ponto).
2. Simulação, cenário “Buraco em cada frame”, intervalo 1, máximo 3 → **Enviar e processar**.
   - [ ] A central mostra o rótulo **Rota simulada**, com a rota tracejada no mapa.

## E. Validações do formulário

Com o painel **Novo envio** aberto, confira:

- [ ] Sem vídeo, sem declaração de conteúdo ou sem trajeto, o botão mostra “Para enviar: …” listando o que falta. Nada é enviado.
- [ ] No Passo 3, escolher **Análise real · Grok** sem marcar a confirmação de privacidade bloqueia o envio com essa mensagem.
- [ ] Se o servidor não tiver chave Grok, aparece o aviso “O servidor não tem chave do Grok configurada”.
- [ ] Um vídeo com mais de 90 s ou 50 MB é apontado antes do envio. O servidor também rejeita.
- [ ] Trocar de tela (Visão geral ↔ Frota) **preserva** o formulário. **Limpar formulário** pede confirmação.

## F. Separação Simulação × Análise real

1. Na frota, clique em **Análise real** no topo.
   - [ ] A lista muda para “Sessões reais”; nenhuma sessão simulada aparece; a central não mostra sessão simulada.
   - [ ] O seletor “Origem dos dados” da Visão geral acompanha a escolha (modo global).
2. Volte para **Simulação**.
   - [ ] As sessões simuladas reaparecem.
3. Na API (http://127.0.0.1:8000/docs), `GET /api/v1/videos?origin=real` não lista vídeos demo.

## G. Erros e resiliência

- [ ] Com a API parada, a frota mostra uma mensagem de erro clara. O formulário preserva os dados após uma falha de envio.
- [ ] Recarregar a página durante o processamento: ao reiniciar a API, tarefas em andamento são marcadas como falhas. Não há retomada automática.

## H. Análise real com Grok (opcional, tem custo)

Só execute com autorização para o gasto e chave configurada **apenas** no `.env` local.

1. **Vídeo sintético (verificação técnica):** **Novo envio** → fixture → **Sintético ou encenado** → trajeto desenhado → **Análise real · Grok** → marque a confirmação de privacidade → avançadas: intervalo 6, máximo 1 → enviar.
   - [ ] A sessão aparece em **Análise real**, com os rótulos **Análise real · Grok** e **Conteúdo sintético**.
   - [ ] Tokens e custo estimado aparecem como estimativa, não como faturamento.
   - [ ] Qualquer detecção num vídeo sintético **não** é evidência de problema real.
2. **Vídeo urbano autorizado (se disponível):**
   - Antes: assista ao vídeo inteiro e confirme que não há rostos ou placas identificáveis, que há autorização de uso e que tem até 90 s, sem áudio relevante. Não há anonimização automática.
   - Declare **Gravação urbana real** e desenhe o trajeto realmente percorrido. Finalidade **Teste** ou **Histórica**, salvo autorização operacional.
   - [ ] Registre na tabela: modelo, latência por frame, tokens, custo estimado, detecções, falsos positivos/negativos percebidos e frames com falha.
   - [ ] As detecções exigem validação humana; a posição é da câmera e não comprova a localização do defeito.

## Registro de execução

| Item | Resultado (ok / falha) | Observações |
|---|---|---|
| 1 Automatizados | | |
| A Envio com trajeto | | |
| B Sincronização | | |
| C Ocorrência | | |
| D Rota simulada | | |
| E Validações | | |
| F Separação | | |
| G Erros | | |
| H Grok (opcional) | | |

Limitações conhecidas: trajeto desenhado não é GPS e os tempos assumem velocidade constante; não há ajuste automático às vias; a caixa delimitadora vale apenas para o frame amostrado; a reprodução não é inferência ao vivo; não há anonimização automática.
