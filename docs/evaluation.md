# Avaliação visual

A equipe relatou, para o pequeno conjunto inicial: buraco identificado; descarte irregular identificado; via em boas condições sem detecção; tampa de inspeção sem detecção. Os registros locais confirmam uma análise `pothole`, uma com duas detecções `illegal_dumping` e análises sem detecções; a associação exata de cada negativo ao seu arquivo depende da identificação da equipe e não é verificada apenas pelos metadados do banco.

| Análise | Modelo | Latência | Tokens entrada / saída | Custo estimado |
|---|---|---:|---:|---:|
| Descarte irregular registrada | Grok 4.7 | 23,93 s | 3.723 / 267 | US$ 0,009048 |
| Imagem de pavimento registrada | Grok 4.7 | 12,443 s | 1.809 / 151 | US$ 0,004524 |
| Frame sintético uniforme de vídeo | Grok 4.7 | 3,080 s por frame | 1.703 / 20 | US$ 0,003526 |

As saídas estruturadas foram validadas e o frame sintético não gerou detecção. O custo usa tarifas globais de referência de US$ 2/M entrada e US$ 6/M saída: não é fatura confirmada e pode variar por modelo, região, cache, raciocínio e preços. O vídeo sintético foi testado em banco isolado e não está no banco operacional nem no repositório.

Esses exemplos não são comprovação estatística de precisão. Prepare conjunto legitimamente obtido e revisado para privacidade, com positivos, negativos e ambíguos rotulados antes da análise. Registre resultados esperados/observados, falsos positivos/negativos, imagens insuficientes, JSON inválido, modelo, versão do prompt, latência, tokens, custo, resolução e tamanho da amostra. Não inclua o provedor demo nas métricas reais.
