## 27/12/2026 — TK.4e: só parte das barras, limites das faixas e armaduras novas nas lajes

**O que mudou**
- «Atualizar pelo Tekla» traz a mudança feita em só parte das barras de uma posição: as que mudaram viram posição nova do detalhe (D-3654).
- Os limites das faixas de estribos mudados lá passam ao desenho, com a cota e a quantidade de cada uma (D-3655).
- As armaduras feitas no Tekla nas lajes entram na planta positiva ou negativa, no lugar delas (D-3656).
- Com a bitola maior, as palavras da chamada guardam o espaço entre elas («25 ø 6.3 C/12»); antes a bitola encostava no espaçamento.
- Barra dobrada de laje sem comprimento declarado: as medidas escritas são pelas faces externas e somam o C.

**Oráculo** (`tests/test_tekla_armaduras_parte.py`): as barras lidas são mudadas à mão; as quantidades, as bitolas, os limites e o lugar das barras no 3D são
conferidos contra os contados no teste. Saiu de `test_tekla_armaduras_volta.py` o teste que exigia que a mudança parcial não viesse, porque agora ela vem.

**Pendências**
- Conferir no Tekla real, com o ok do Eng. Rodrigo.
- Barras do cálculo mudadas nas plantas de laje e barras inclinadas em relação à laje continuam listadas.
