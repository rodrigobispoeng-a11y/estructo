## 28/12/2026 — MET.30h O trecho horizontal do símbolo de solda em qualquer lugar

Pedido do Eng. Rodrigo de 28/12/2026: posicionar o trecho horizontal livremente, como as tags, com a ponta fixa no ponto da solda.

- Arrastar o símbolo por qualquer traço leva o trecho com o cursor. Antes ele pulava de lado quando o joelho passava pela ponta; agora a linha de
  chamada chega na extremidade do lado da ponta e o trecho não pula, nem em cima dela. O campo novo é `sentido`, na especificação, só quando difere do
  automático; vai no projeto e no DXF.
- Mover a ponta ou dobrar a linha não leva mais o trecho junto. O grip do joelho continua com o sentido automático; «Arrumar tags» também.
- A solda da folha da base e a do pino do steel deck saíam em linhas soltas, que o editor não arrastava: agora são o mesmo símbolo editável, com as
  mesmas informações. Tipo novo na janela da solda: «Pino» (AWS A2.4, círculo com o X).
- A caixa da folha conta o símbolo inteiro: os detalhes ao lado dele se afastam o que a cauda ocupa.

Oráculo: posições por conta à mão em `tests/test_trecho_da_solda_met30h.py`. Capturas por `tools/bench/capturar_met30h.py`.

Tela aprovada pelo Eng. Rodrigo em 28/12/2026, às 22h05 UTC.

**Pendências:** os desenhos já gerados ganham o símbolo inteiro da base e do pino quando forem gerados de novo. O detalhe da calculadora
«Ligação metálica» sai direto em DXF, sem editor, e não mudou.
