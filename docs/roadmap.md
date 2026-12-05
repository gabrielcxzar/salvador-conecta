# Roadmap

## P0 — apresentação

- Demonstrar coleta real e revisão local; validar futuramente uma detecção positiva em captura embarcada legítima e autorizada. As três análises reais observadas retornaram imagem insuficiente.
- Validar um vídeo urbano autorizado e revisado para privacidade com o Grok; medir latência, custo e falhas. O frame sintético já foi testado, mas não comprova qualidade em trajeto real.
- Ensaiar a tela de monitoramento embarcado como reprodução de análise já executada, com rota identificada.
- Conferir fontes e localização antes de mostrar dados territoriais e comparação de fatores; dados ausentes não devem virar valores fictícios.
- Resolver erros críticos de UX e executar o fluxo completo em ambiente controlado; preparar contingência demo e ensaiar apresentação.

## P1 — evolução

- Cobertura territorial e pontos cegos, com critérios de observação e incerteza.
- Melhorar sugestões de deduplicação e métricas de qualidade com dados rotulados.
- Anonimização automatizada, sujeita a validação humana; política de descarte.
- Medir custo e melhorar seleção de frames. Amostragem fixa e limite de frames já existem; seleção adaptativa é futura.

## P2 — produto futuro

- Integração institucional e pilotos autorizados em veículos, com GPS sincronizado real.
- Processamento na borda e modelos especializados, condicionados a avaliação técnica e privacidade.
- PostgreSQL/Supabase validado, autenticação/autorização robustas, retenção, observabilidade e infraestrutura de produção.
