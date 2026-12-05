# Arquitetura

React/TypeScript, Leaflet e OpenStreetMap consomem FastAPI. O SQLite permanece local; SQLAlchemy, migração Alembic e atualização aditiva idempotente preservam bancos existentes. Antes da missão 02 foi criado backup com API de backup SQLite em `backups/`, que não é versionado. A aplicação e os arquivos locais não possuem autenticação e devem permanecer em ambiente controlado.

O provedor Grok é acessado apenas no backend; demo é explícito. Imagens são reprocessadas com Pillow. Vídeos MP4 são limitados a 50 MB e 90 segundos, transcodificados com FFmpeg para H.264 **sem áudio**, e seus frames são selecionados com OpenCV. Até 10 frames são processados sequencialmente em intervalos de pelo menos 1 segundo; resultados parciais são registrados após cada frame. O envio ao Grok exige confirmação do operador de que o vídeo inteiro foi revisado e não contém rostos ou placas identificáveis. Não há anonimização automática. O vídeo transcodificado e evidências ficam armazenados localmente até descarte manual; arquivos temporários de entrada são removidos. Configurar política de retenção antes de qualquer operação real.

O servidor executa processamento em segundo plano no próprio processo. Um reinício marca tarefas em andamento como falhas; não há retomada automática. Uma rota sem GPS é simulada; uma rota fornecida é interpolada linearmente e não é verificada automaticamente. A tela reproduz o vídeo e os resultados já processados; isso não é transmissão ou inferência ao vivo.

O formulário extrai EXIF de GPS/data no backend antes de remover metadados; localização, geolocalização do navegador e ponto no mapa são aproximados e nunca aprovados automaticamente. A posição do dispositivo/câmera pode diferir da posição do defeito. A pesquisa de logradouro usa Nominatim via backend, com pedido por ação explícita, User-Agent próprio, cache de uma hora e espaçamento de pelo menos 1,1 s. Não há autocomplete. `GEOCODER_URL` permite trocar o serviço sem atualizar o frontend. Esta implementação local pressupõe **um único processo** fazendo buscas; cache e limite em memória não coordenam múltiplos processos, portanto uma operação real precisaria de controle compartilhado ou outro provedor. Não envie dados pessoais ou confidenciais ao Nominatim. A equipe optou por usá-lo pontualmente nesta aplicação e deve respeitar integralmente a [política oficial](https://operations.osmfoundation.org/policies/nominatim/), em particular limite global de 1 pedido/s, atribuição e proibição de autocomplete.

## Prioridade

Versão 2 padrão: severidade até 30, persistência até 15, proximidade de serviços até 20, acessibilidade até 20 e vulnerabilidade até 15. A versão 1 pode ser selecionada por `PRIORITY_VERSION=1.0` para recálculos. A persistência usa dias com captura operacional conhecida; uma imagem histórica ou de teste não prova persistência atual. O fator de localização exige confirmação manual para dados reais. A renda e o entorno do IBGE são apresentados como contexto, sem converter em vulnerabilidade. Na ausência de dado, o componente é indisponível e a pontuação é parcial; a lista não ranqueia parciais por escore em relação às completas. Risco imediato é sinalização manual independente.

## Dados geográficos

O SQLite contém pontos OSM e malha/indicadores agregados IBGE. Fontes, datas, variáveis, limites e scripts estão em [metadata.md](../data/geo/metadata.md). Proximidade é distância em linha reta, não demonstra acesso, bloqueio ou disponibilidade de serviço. Um setor não representa características de cada pessoa. A confirmação manual da posição não equivale a verificação automática de GPS. Não há integração oficial com veículos, órgãos ou concessionárias.

## Evolução futura

Um detector especializado na borda poderia selecionar candidatos, seguido por Grok para validação complementar e enriquecimento, revisão humana, consolidação e priorização determinística. Não há treinamento de YOLO, nem ganhos de precisão ou economia medidos. Um piloto exigiria revisão de termos de tratamento, segurança, anonimização, autenticação e avaliação jurídica e institucional.
