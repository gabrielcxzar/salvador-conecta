# Instruções para agentes — Salvador Conecta

Leia este arquivo antes de alterar o projeto. Depois leia `docs/handoff.md`, `docs/project-context.md`, `docs/architecture.md`, `docs/contracts.md` e `docs/progress.md`; consulte `docs/decisions.md`, `docs/data-sources.md` e `docs/privacy-and-security.md` conforme a tarefa. A solicitação explícita mais recente da equipe prevalece sobre decisões anteriores compatíveis.

A `main` é a única branch oficial de desenvolvimento. A versão de apresentação anterior é `v1.0.0-hackathon`; a missão 08 atualiza a experiência e a portabilidade. Testes de bancada com fotos exibidas em monitor nunca comprovam problemas no local do celular. Não faça chamadas pagas sem autorização; preserve revisão humana de privacidade.

## Produto

MVP do Salvador Smart City Hack: inteligência territorial para zeladoria urbana. A tese é melhorar decisões de investimento e equidade, não apenas detectar buracos. Detecções são preliminares; prioridade é experimental e explicável; revisão humana é obrigatória. Não invente dados, ganhos, integração com órgãos, cobertura nem precisão. Não trate ausência de detecção ou reclamações como ausência de problemas.

## Arquitetura e convenções

React/TypeScript/Vite em `frontend/`; FastAPI, SQLAlchemy, provedores em `backend/app/`; SQLite local; migrações em `backend/migrations/`; fontes em `data/geo/`; importação e seed em `scripts/`. Preserve a interface abstrata de IA. IA interpreta imagens; localização, deduplicação, prioridade e ciclo de vida usam regras determinísticas. Antes de alterar endpoints, modelos ou comportamento, atualize `docs/contracts.md` e os consumidores. Prefira mudanças pequenas, sem microsserviços, filas distribuídas ou complexidade não solicitada.

## Segurança e dados

Nunca versione `.env`, credenciais, bancos operacionais, uploads, backups, logs privados ou evidências de usuários. Não imprima segredos. Preserve dados existentes; não execute seed ou migração em banco utilizado sem verificar consequências e backup. `scripts/seed_demo.py` remove registros demo. Demo e análise real são origens distintas da origem e precisão das coordenadas; não misture evidências. Capture, envio, processamento e validação são datas diferentes. Uma localização simulada, informada ou da câmera não comprova a posição do defeito. Não atribua precisão ou vulnerabilidade se ausente. Nunca apresente uma avaliação incompleta como baixa prioridade nem compare diretamente com completa. Risco imediato sinalizado independe do escore.

Vídeo e imagens só seguem para serviços externos após revisão de privacidade confirmada; não há anonimização automática. Não gravar áudio, identificar pessoas ou incentivar câmeras individuais em trabalhadores. Não há conformidade LGPD ou integração institucional comprovada. Identifique reprodução e rotas simuladas. Não extraia Street View sem permissões. Use dados OSM/IBGE conforme metadados e licenças. Nominatim: busca explícita, sem autocomplete, cache, máximo um pedido/s global; o limite implementado é apenas por processo e serve ao protótipo local.

## Testes, documentação e Git

Inspecione estado e dados antes de agir. Teste com banco e mídia isolados; execute testes pertinentes e build, e informe falhas. Não faça chamadas pagas à IA sem necessidade autorizada; resultados simulados nunca devem se passar por reais. Atualize contratos, arquitetura, progresso e documentação de fontes quando necessário.

Após cada unidade coerente de mudança: teste, documente, revise o diff e staged, audite segredos, crie commit Conventional Commits (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `security`), faça push e confirme o commit remoto. Não invente histórico retroativo, não faça force push, não apague dados e não altere repositórios externos ao escopo. Se testes, credenciais ou push falharem, informe explicitamente e preserve trabalho; nunca afirme publicação sem verificar o remoto.
# Coleta embarcada experimental

O receptor público isolado roda apenas em loopback na porta 8003 e não carrega o backend administrativo nem a chave Grok. A equipe autorizou túnel HTTPS sem login por e-mail, com pareamento temporário e token; nunca exponha a API 8002, imagens privadas ou administração. As capturas aguardam revisão humana explícita antes do Grok, sem fallback demo, e o GPS representa a câmera, não o defeito. Ausência de GPS impede análise georreferenciada. Não executar chamadas pagas sem autorização. Dados locais do coletor são privados e ignorados pelo Git. Consulte `docs/contracts.md` e `docs/handoff.md`.
