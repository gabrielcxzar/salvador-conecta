# Estado de implementação — missão 02

A primeira chamada Grok registrada terminou em `completed`: modelo `grok-4.7`, 12.443 ms, 1.809 tokens de entrada, 151 de saída, JSON validado e ocorrência e evidência persistidas. A estimativa usando preço global de US$ 2/M tokens de entrada e US$ 6/M de saída é US$ 0,004524, sem confirmar faturamento, cache, endpoint ou condições de créditos. A localização dessa ocorrência é simulada e sua data de captura não estava registrada. Não se trata de comprovação de problema atual naquela coordenada.

Foram adicionados dados OSM (779 pontos com nome, versão do servidor de 24/07/2026) e IBGE (4.542 setores de Salvador, 4.504 registros de indicadores com pelo menos uma fonte; cobertura efetiva das variáveis varia). As fontes e dicionários são descritos em `data/geo/metadata.md`. A API e a interface oferecem camadas, contexto para posição confirmada, datas separadas, pontuação parcial, métricas de análise, comparação, vídeo com amostragem, progresso, falhas parciais e tela de reprodução de frota. Vulnerabilidade real permanece indisponível.

Os testes são executados contra banco e mídia isolados, e a comparação com o backup confirmou a preservação das colunas originais dos registros anteriores. Nesta sessão, 11 testes Pytest passaram, incluindo vídeo com três frames e falha parcial, remoção de áudio, contrato Grok com HTTP simulado, geoprocessamento, temporalidade e deduplicação; o build passou. Playwright validou camadas OSM/IBGE, indicadores da primeira análise, upload de vídeo demo e sincronização do marcador; a migração Alembic passou em SQLite novo. A integração de vídeo com Grok usa o mesmo adaptador, mas não foi executada com vídeo real e créditos. Falsos positivos, falsos negativos, precisão e custo real de vídeo não foram medidos. Nenhuma anonimização automática de rostos/placas está implementada. Dados geográficos não são completos nem um cadastro oficial atualizado.

## Missão 03

O banco existente foi inspecionado e protegido com backup; não foi executado seed nem migração. A chamada registrada de 23.930 ms teve 3.723 tokens de entrada, 267 de saída, JSON válido e modelo `grok-4.7`; custo estimado pela tarifa global é US$ 0,009048, sem confirmação do faturamento. O conjunto relatado pela equipe é pequeno e não mede precisão estatística. A interface de análise recebeu localização por EXIF, pesquisa explícita de endereço, mapa e geolocalização autorizada, além de preservação de formulário e confirmação de descarte. A escolha do provedor acompanha o modo demo/real. Localização e precisão informadas são guardadas no JSON da tarefa, sem alteração do esquema. A frota preserva formulário entre páginas, atualiza o painel durante o processamento e sugere revisão de detecções próximas em frames do mesmo vídeo.

Em banco isolado, um vídeo cinza gerado para teste foi analisado realmente pelo Grok: um frame, JSON válido, nenhuma detecção, 3.080 ms, 1.703 tokens de entrada e 20 de saída; custo estimado US$ 0,003526, não faturamento confirmado. Esse teste técnico não mede detecção de problemas em vídeo. Passaram 14 testes Pytest, build frontend e Playwright para fechamento/preservação de modais, localização por mapa/endereço/dispositivo, ausência de EXIF, upload demo e processamento de vídeo demonstrativo. A consulta de endereço real retornou resultados para um logradouro público de Salvador; no Playwright o retorno foi simulado. Os testes utilizaram uma cópia isolada e não alteraram registros do banco principal.

## Missão 04 — preservação

Antes do baseline, não havia commits nem remoto. Os dados operacionais e a chave foram excluídos da publicação; arquivos brutos OSM/IBGE são obtidos pelos scripts, não distribuídos. A validação local repetiu 14 testes Pytest, build frontend, migrações em SQLite novo e verificou frontend e API em execução; npm audit de dependências de produção informou zero vulnerabilidades. A auditoria de conteúdo staged deve ser repetida a cada mudança e não substitui revisão humana. Para obter hash e confirmar publicação use os comandos de `handoff.md`.

## Missão 05 — monitoramento da frota (branch `feat/fleet-monitoring-ux`)

Trabalho em branch própria; merge na `main` somente após comunicação com a equipe. Ambiente recriado do zero em clone limpo (Python 3.13.7, Node 22.23.2, npm 10.9.8 — versões diferentes das observadas antes, sem falhas encontradas), com banco local isolado `salvador-dev.db` e testes em banco temporário.

Etapa 1 — backend e contrato:
- `media_source=synthetic|recorded|unknown` declara o conteúdo do vídeo, separado da origem da análise (`origin=demo|real`) e da origem da rota. Vídeo sintético não aceita `purpose=operational`. Registros legados aparecem como `unknown`.
- `route_timing=distance` aceita rota desenhada (`{lat,lon}`) e o backend atribui os tempos pela distância acumulada sobre a duração medida pelo OpenCV (`route_method=drawn`). Isso evita divergência entre a duração lida pelo navegador e a do servidor. Rota com horários (`timed`) e simulada continuam.
- `GET /videos?origin=` separa sessões demo e reais (antes o seletor misturava ambas) e traz rótulos, contagem de detecções e falhas.
- `GET /videos/{id}` inclui `events`: detecção por instante, posição interpolada da câmera, evidência, ocorrência atual, associação sugerida e estado de prioridade. Mídia aceita `Range` (206) para buscar instantes.
- Migração Alembic `c41f7a2e` (colunas anuláveis em `videos`) e atualização aditiva em SQLite legado. Upgrade/downgrade testados em SQLite temporário; atualização aditiva testada em tabela legada com registro preservado.
- 16 testes Pytest passaram (14 anteriores + rota desenhada + separação/eventos/Range).
