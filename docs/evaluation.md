# Avaliação visual

A equipe relatou, para o pequeno conjunto inicial: buraco identificado; descarte irregular identificado; via em boas condições sem detecção; tampa de inspeção sem detecção. Os registros locais confirmam uma análise `pothole`, uma com duas detecções `illegal_dumping` e análises sem detecções; a associação exata de cada negativo ao seu arquivo depende da identificação da equipe e não é verificada apenas pelos metadados do banco.

| Análise | Modelo | Latência | Tokens entrada / saída | Custo estimado |
|---|---|---:|---:|---:|
| Descarte irregular registrada | Grok 4.7 | 23,93 s | 3.723 / 267 | US$ 0,009048 |
| Imagem de pavimento registrada | Grok 4.7 | 12,443 s | 1.809 / 151 | US$ 0,004524 |
| Frame sintético uniforme de vídeo | Grok 4.7 | 3,080 s por frame | 1.703 / 20 | US$ 0,003526 |

As saídas estruturadas foram validadas e o frame sintético não gerou detecção. O custo usa tarifas globais de referência de US$ 2/M entrada e US$ 6/M saída: não é fatura confirmada e pode variar por modelo, região, cache, raciocínio e preços. O vídeo sintético foi testado em banco isolado e não está no banco operacional nem no repositório.

Esses exemplos não são comprovação estatística de precisão. Prepare conjunto legitimamente obtido e revisado para privacidade, com positivos, negativos e ambíguos rotulados antes da análise. Registre resultados esperados/observados, falsos positivos/negativos, imagens insuficientes, JSON inválido, modelo, versão do prompt, latência, tokens, custo, resolução e tamanho da amostra. Não inclua o provedor demo nas métricas reais.
# Avaliação da coleta embarcada — missão 06.1

Atualização da equipe na missão 08: a câmera do smartphone fotografou imagens de pavimentos exibidas em monitor e foram observadas detecções positivas. Os registros locais incluem análises Grok anteriores com ocorrências. Trata-se de teste de bancada, não de validação em ônibus ou vias públicas; a localização registrada é a do celular. Não houve nova chamada paga nesta missão. O novo prompt e os contratos de positivo, negativo e imagem insuficiente foram testados com respostas simuladas; isso não mede o efeito do prompt sobre o Grok real.

Registros locais confirmam 20 capturas em duas sessões de smartphone, com GPS associado e precisão informada entre aproximadamente 16,8 e 29,0 m. Foram registradas três análises reais anteriores pelo Grok 4.7, com JSON válido e latências de 4.057, 5.002 e 6.660 ms; as três retornaram `image_assessment=insufficient` e nenhuma ocorrência. A avaliação insuficiente não demonstra ausência de problemas nem comprova defeito no pipeline. Ainda falta validar uma detecção positiva com captura embarcada apropriada; o conjunto não permite inferência estatística sobre precisão.

As imagens armazenadas têm 480 × 640 pixels. Uma amostra revisada enquadrava ambiente interno, portanto não demonstra visibilidade de pavimento; não se pode generalizar a causa das respostas do modelo para todas as fotos. A triagem experimental de nitidez e iluminação descrita em `docs/progress.md` é uma heurística local, sem garantia de qualidade ou adequação semântica. Nesta missão não houve novas chamadas pagas.
