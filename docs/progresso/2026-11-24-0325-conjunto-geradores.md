# 24/11/2026 03h25 UTC: o ferro como conjunto em todos os geradores

Pedido do Eng. Rodrigo (23/11/2026, «pode fazer» de 24/11/2026): o que a viga já fazia vale para pilar, sapata e viga
alavanca, blocos, muro e escada. Cada gerador grava `ObjetoDesenho.conjunto` («N1», ou «N3|N4» na chamada comum) no
ferro, no croqui, nos círculos das barras cortadas, nos textos e nas faixas; o Delete de um ferro no editor leva tudo.

## O que mudou

- `sapata_desenho._Folha`: conjunto corrente (`no_conjunto(*chaves)`) e a lista `_Objetos`, que carimba o conjunto
  corrente no objeto novo sem conjunto. A folha serve sapata, alavanca, blocos, muro e escadas. O documento continua
  com a mesma lista (a tabela entra depois de criado o documento); copiada, serializada ou refeita por
  `dataclasses.asdict`, ela vira uma lista comum.
- Pilar (`pilar_detalhe`): `_do_conjunto` nas barras em pé, esperas e textos de faixa; seções (retangular, circular,
  composta), símbolos, chumbadores, grampos, estribos, croquis e legenda pela posição.
- Sapata e viga alavanca: planta, cortes, croquis, seção da viga, corte longitudinal e chamadas.
- Blocos: `bloco_desenho._da_peca` nos croquis; planta, cortes, pele e faixas em 1, 2, 3–5, maiores e poligonais;
  `croqui_fechado` do bloco de duas estacas agora grava o conjunto também chamado como função (bloco de uma estaca).
- Muro: `_do_grupo` nas fichas; seção dos ferros, faixas corridas (com as camadas juntas «N7|N8»), leques, corridos
  e ferros só da relação.
- Escadas: lisa (corte e corte da rotina, faixas, barras fora), plissada (estribos, pontas, transversais, patamar) e
  espinha de peixe / balanço (barras da viga, negativas, distribuição, estribo).

- Estacas (FundaCalc, «prossiga» de 24/11/2026): o gerador do DXF grava a chave no XDATA (app ESTRUCTO) de cada
  entidade do ferro (elevação, seção, croquis, faixas, chamadas); `estacas.detalhe.documento` importa por camada e
  conjunto e grava a chave nos objetos e nos ferros da relação.
- Tela (24/11/2026): sapatas e blocos com o ferro ciano em tudo; pilar nos cortes da sapata e da alavanca branco
  (nível «Pilar no corte», camada do pilar no DXF).

## Testes

- `tests/test_conjunto_geradores.py` (novo): no edifício-modelo e nas escadas avulsas, nada nos níveis de armadura fica
  sem conjunto; todo ferro é do conjunto da posição; apagar o ferro de cada posição tira a barra, os círculos e os
  textos e mantém os ferros das outras posições.
- Rodados só os testes do item (pilar, sapata, alavanca, blocos, muro, escadas, conjunto): passam. Suíte completa só
  depois do ok do Eng. Rodrigo.

## Pendências

- Forma, cotas gerais, lastro, títulos e tabela ficam fora de conjunto de propósito.
