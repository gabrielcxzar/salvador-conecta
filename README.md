# Salvador Conecta

**Cada trajeto transforma a cidade.** MVP de inteligência territorial para zeladoria urbana desenvolvido no Salvador Smart City Hack. A proposta aproveita imagens de deslocamentos autorizados para identificar possíveis problemas, reunir evidências e apoiar decisões de intervenção por impacto social e equidade. Ainda não existe integração oficial com veículos ou órgãos públicos.

O diferencial pretendido é combinar detecção, sugestões revisáveis de duplicidade, prioridade explicável, contexto territorial e acompanhamento de intervenções. A análise visual é preliminar, a prioridade é experimental e a decisão permanece humana. Consulte [contexto](docs/project-context.md), [arquitetura](docs/architecture.md) e [transferência](docs/handoff.md).

## O que existe

- Dashboard React/TypeScript/Vite com Tailwind, Leaflet e mapa OpenStreetMap; filtros, evidências, histórico, fatores de prioridade e comparação.
- FastAPI, SQLAlchemy, Pydantic e Alembic; SQLite local por padrão. PostgreSQL/Supabase é possibilidade futura **não testada**.
- Análise de imagem com EXIF, endereço, mapa ou geolocalização autorizada; provedor demo e adaptador Grok configurável. A posição indicada é aproximada e pode ser a da câmera.
- Upload MP4, remoção de áudio, amostragem OpenCV, processamento de frames e central de frota: trajeto desenhado no mapa (ou rota simulada), declaração de conteúdo sintético/real, sessões separadas por origem e reprodução sincronizada de vídeo, mapa, eventos e evidências com salto ao instante. Reprodução não é inferência ao vivo. Roteiro de testes em [docs/roteiro-testes-frota.md](docs/roteiro-testes-frota.md).
- Sugestões de duplicidade, revisão humana, prioridade experimental v2 e fluxo de intervenção/verificação. Dados territoriais OSM e IBGE são importados por scripts; o repositório não contém as bases brutas.
- Coleta por smartphone real, com câmera, GPS, pareamento temporário, HTTPS, revisão de privacidade, triagem local OpenCV e sessões; a análise real reutiliza o Grok 4.7.

## Instalação limpa — Windows PowerShell

Requisitos: Git, Python com ambiente virtual e Node.js/npm. Desenvolvimento observado em Python 3.14.2, Node 26.14.0 e npm 11.21.3. O uso de outras versões não foi validado. Abra dois terminais na raiz do clone. Instalação baixa pacotes da internet; não execute seed em banco que deseje preservar.

```powershell
git clone https://github.com/gabrielcxzar/salvador-conecta.git
cd salvador-conecta
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend\requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Opcionalmente edite `.env` local. Para o modo demo a chave não é necessária. Para Grok, defina `XAI_API_KEY` **somente nesse arquivo ou em variável do servidor**, e opcionalmente `XAI_MODEL=grok-4.7`. Nunca a inclua em commits. `GEOCODER_URL`, `PRIORITY_VERSION`, `DEDUP_METERS`, `DEDUP_DAYS`, `DATABASE_URL` e `UPLOAD_DIR` são configuráveis; veja `.env.example`.

```powershell
# Somente para banco demonstrativo novo: cria tabelas e dados sintéticos.
# O script remove registros demo existentes; nunca o use em dados a preservar.
.\.venv\Scripts\python scripts\seed_demo.py
.\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

```powershell
# Segundo terminal, a partir da raiz do clone
cd frontend
npm ci
$env:VITE_BACKEND = 'http://127.0.0.1:8002'
npm run dev -- --host 127.0.0.1 --port 5174
```

Frontend: http://127.0.0.1:5174. API: http://127.0.0.1:8002/docs. SQLite padrão `salvador.db` e uploads são criados na pasta de execução e ignorados pelo Git. A aplicação faz inicialização de tabelas e atualização aditiva de SQLite legado; em banco novo, também pode ser inicializada com `.\.venv\Scripts\python -m alembic -c backend\alembic.ini upgrade head` **antes** de criar tabelas. Em banco existente sem controle Alembic, faça backup e confira o esquema antes de qualquer `stamp` ou migração.

Se 8002 ou 5174 estiver ocupada, identifique os processos antes de encerrá-los. Se usar outra porta para Uvicorn, ajuste `VITE_BACKEND` no terminal do frontend; escolha também outra porta Vite. O argumento `--bypass-lock` é necessário apenas se houver outro Vite do mesmo projeto ativo. A administração do coletor permite por padrão as origens locais 5174 e 5173; origens alternativas devem ser definidas explicitamente em `COLLECTOR_ADMIN_ORIGINS` no processo do backend.

## Dados, modos e segurança

Em **Simulação**, respostas e seed são identificados como sintéticos. Em **Análise real**, selecione o Grok e confirme que todo o material foi revisado, está autorizado e não contém rostos ou placas identificáveis. O sistema não faz desfoque automático. Falhas reais não se convertem silenciosamente em demo. Não armazene nem envie material pessoal ou confidencial sem tratamento adequado. A instalação não tem autenticação robusta: use apenas ambiente local controlado.

Os arquivos de origem territorial não são publicados. Para obter dados, revise [fontes e limitações](docs/data-sources.md) e use os importadores com `--download`; resultados podem mudar e os serviços externos podem falhar. O Nominatim é uma busca explícita, não autocomplete; siga sua [política](https://operations.osmfoundation.org/policies/nominatim/). A implementação limita um processo local, não uma implantação distribuída.

## Testes

```powershell
.\.venv\Scripts\python -m pytest backend\tests -q
cd frontend
npm run build
```

Os testes backend criam banco e mídias temporários. Os testes de navegador exigem Chrome, servidores isolados e fixtures; instruções em [testing.md](docs/testing.md). Veja [avaliação](docs/evaluation.md) para resultados reais já observados e suas limitações.

## Limitações

Sem autenticação, anonimização automática, política operacional de retenção, implantação de produção, cobertura territorial calculada ou integração oficial. O modelo não foi avaliado estatisticamente e vídeo urbano real ainda precisa de validação. Dados de renda do Censo 2022 são históricos e agregados; não são índice oficial de vulnerabilidade. Consulte [roadmap](docs/roadmap.md) e [segurança](docs/privacy-and-security.md).

O ícone e partes da estrutura inicial do frontend vieram do template Vite; sua licença está em [THIRD_PARTY_VITE_LICENSE.txt](THIRD_PARTY_VITE_LICENSE.txt). Essa licença de terceiros não define automaticamente a licença do código próprio do projeto.
# Coleta embarcada com smartphone

Além dos terminais do backend e frontend, use dois terminais PowerShell na raiz do projeto: um para o receptor e outro para o túnel.

```powershell
.\.venv\Scripts\python -m uvicorn app.collector_public:app --app-dir backend --host 127.0.0.1 --port 8003 --no-access-log
.\.tools\cloudflared.exe tunnel --url http://127.0.0.1:8003 --no-autoupdate
```

Instale o `cloudflared` oficial caso necessário: https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/. Por decisão da equipe, a página é pública sem autenticação por e-mail; a coleta exige pareamento temporário e token. Compartilhe o endereço e o código apenas com participantes autorizados. Na central local, abra **Coleta embarcada**, informe a URL HTTPS do túnel se não estiver preenchida e gere o pareamento. No celular, abra o endereço ou QR Code, digite o código mostrado no computador, permita câmera e GPS e inicie. A chave de pareamento nunca integra a URL. O servidor aceita até dez capturas por sessão, em intervalos de cinco segundos; sem GPS elas ficam pendentes de localização.

O código de pareamento expira em cinco minutos e a sessão em 30 minutos. Após cinco tentativas inválidas, encerre a sessão e gere outra no computador. A página pública não dá acesso às imagens, ao banco, à API principal ou às operações administrativas. Quando não estiver em uso, encerre o túnel.

Revise cada imagem localmente; somente selecione e confirme envio para Grok quando não houver pessoas, placas ou outros identificadores. O envio é real, pode ter custo e não utiliza resultado demo. Para encerrar, use o botão no celular, encerre a sessão na central se necessário e pare o túnel e o receptor com Ctrl+C em seus terminais. A captura requer página aberta em primeiro plano; não a opere durante a condução. `COLLECTOR_DIR` define o armazenamento local isolado e ignorado pelo Git; mantenha o mesmo valor em ambos os servidores. Sem anonimização automática validada, não enviar imagens identificáveis. Uma leitura GPS representa a posição aproximada da câmera, não a posição comprovada do defeito.

A galeria agrupa capturas por sessão, distingue resultado insuficiente de ausência de problemas e oferece triagem de qualidade visual local e experimental. A triagem não garante enquadramento ou utilidade da imagem e não substitui a revisão. `COLLECTOR_BLUR_THRESHOLD`, `COLLECTOR_LIGHT_MIN` e `COLLECTOR_LIGHT_MAX` configuram os limites documentados em `docs/contracts.md`; imagens sinalizadas continuam acessíveis e selecionáveis manualmente.
