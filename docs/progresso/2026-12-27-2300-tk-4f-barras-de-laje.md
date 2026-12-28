## 27/12/2026 — TK.4f: barras do cálculo mudadas nas plantas de laje e barras inclinadas

**O que mudou**
- «Atualizar pelo Tekla» traz as barras do cálculo mudadas lá nas plantas de armação da laje: bitola, aço, espaçamento, extensão da faixa, comprimento e dobras, em todas
  as barras ou só em parte (D-3657).
- As armaduras em qualquer direção entram na planta na inclinação delas, com a faixa perpendicular (D-3658).
- A chamada das barras que vêm do Tekla muda de lado ou de lugar quando cruzaria outro texto, com uma folga em volta.

**Oráculo** (`tests/test_tekla_faixas_da_laje.py`): as barras lidas são mudadas à mão; as quantidades, os comprimentos, os limites das faixas e o lugar de cada barra no 3D
são conferidos contra os contados no teste.

**Teste antigo mudado** (`tests/test_tekla_armaduras_parte.py`): saiu a parte que exigia que a mudança das barras do cálculo da laje só fosse listada, porque agora ela vem.
O caso da barra não paralela à laje deu lugar ao da barra com a dobra deitada, que continua listada.

**Revisão independente**: reprovou a primeira versão com sete defeitos, todos em lajes vizinhas, na nervurada ou no detalhe renumerado ou editado depois da volta (barras
repetidas a cada leitura, exceção com a tela da nervurada, 3D da inclinada editada, laje vizinha que andava). Corrigidos, cada um com teste. A segunda
rodada achou mais um: a faixa mudada aqui e lá ao mesmo tempo, que agora é conflito. Mais de 400 sequências sorteadas de mudanças dos dois lados, em sete modelos de laje.

**Pendências**
- Nenhuma. A rodada no Tekla real foi feita em 28/12, sem salvar, e tudo veio certo (`docs/inventario/TEKLA-PONTE.md`).
