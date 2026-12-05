# Decisões registradas

| Decisão | Motivo e limites |
|---|---|
| React, TypeScript, Vite, Tailwind e Leaflet | Interface responsiva e mapa com implementação rápida; shadcn não é requisito funcional. |
| Python/FastAPI, SQLAlchemy e Pydantic | Integração simples com visão, validação de dados e API pequena. |
| SQLite local, PostgreSQL futuro | Rodar no hackathon sem serviço externo; PostgreSQL/Supabase não foi validado. Não migrar dados existentes sem plano e backup. |
| Grok 4.7 e interface de provedor | Entrada de imagem e JSON estruturado, com chamada real registrada; o adaptador permite trocar fornecedor sem mover regras de negócio. Créditos e desempenho precisam ser acompanhados. |
| Demo separada de análise real | Fixtures são explicitamente simuladas; falha real nunca vira demo silenciosamente. Origem da análise difere de origem da localização. |
| EXIF, endereço, mapa, dispositivo ou coordenadas | Reduz digitação; cada método é aproximação da câmera/ponto. GPS, geocodificação e consentimento não confirmam automaticamente o defeito. |
| Deduplicação revisável | Categoria, distância e tempo geram candidatos; proximidade da câmera em frames de um vídeo também pode sugerir revisão. Não há fusão automática por distância. |
| Prioridade determinística v2 | Severidade 30, persistência 15, serviços 20, acessibilidade 20, vulnerabilidade 15. Fatores e fontes são explicados. A v1 continua selecionável para recálculo; regras são experimentais. |
| Dados ausentes e risco imediato | Escore é parcial e não se compara diretamente ao completo; risco reportado é independente. Renda IBGE não é automaticamente índice de vulnerabilidade. |
| Revisão humana e ciclo de intervenção | Evidência não é fato confirmado; verificação posterior exige captura operacional e decisão humana. |
| Vídeo e segurança | MP4 limitado, FFmpeg remove áudio, OpenCV amostra frames, Grok por adaptador e privacidade revisada antes do envio. Rota simulada ou não verificada é identificada; reprodução não é inferência ao vivo. |
| Sem câmeras individuais em motoboys | Segurança territorial e ausência de método comprovadamente seguro; não se exige interação durante condução. |
| Futuro híbrido na borda | Detector especializado pode selecionar candidatos para validação multimodal e humana. É hipótese, sem economia ou precisão medida; não há treinamento YOLO no MVP. |
