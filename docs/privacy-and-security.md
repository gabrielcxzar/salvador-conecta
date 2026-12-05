# Privacidade e segurança

O MVP é local e não possui autenticação ou autorização para acesso às imagens. Não exponha a aplicação publicamente. Não há reconhecimento facial, acompanhamento de pessoas nem coleta de áudio pretendidos; FFmpeg remove áudio do vídeo processado. Metadados são lidos localmente e as imagens são reprocessadas antes do envio.

Não há desfoque automático garantido. Um operador deve revisar imagem ou todo o vídeo, confirmar que rostos e placas não são identificáveis e possuir autorização antes de usar um provedor externo. Uma confirmação manual não é uma garantia técnica. Armazene o mínimo, controle acesso, defina retenção e descarte e faça avaliação jurídica e institucional antes de piloto real. Não afirme conformidade integral com LGPD.

`.env`, credenciais, bases, uploads, backups, vídeo, imagens e capturas de teste não pertencem ao Git. A configuração do provedor fica somente no backend. Uma falha de chamada real não ativa automaticamente demo. Não registre nem cole tokens em logs, URLs, documentação ou chat. Se segredo aparecer em histórico, interrompa a publicação, revogue/rotacione e trate o histórico antes de prosseguir.

Posição de EXIF/dispositivo/rota pode ser da câmera e não do problema; endereço e ponto escolhido são aproximações. EXIF sem fuso exige confirmação, captura ausente não é data de processamento. Ocorrências simuladas são identificadas; dados históricos não comprovam persistência atual. O mapa e suas fontes públicas não identificam indivíduos, mas devem ser avaliados quanto a licença, privacidade e atualidade antes de qualquer uso operacional.
