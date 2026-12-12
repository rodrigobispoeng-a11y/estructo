## 12/12/2026 — VI.10b3h5: malha da nervurada nas células sem fôrma como o TQS (D-1941)

**Item:** carga vertical da torre da OBRA-8 (thread «Igualar as células maciças da nervurada na OBRA-8»).

**O que mudou:**
- `estructo/analitico/grelha.py`: critério `grelha_nervurada_celulas_tqs` (padrão 0). Com 1, na nervurada
  bidirecional: `nervuras_largas` junta numa barra só as nervuras da fileira sem nenhuma fôrma (meio do vão, largura de
  face a face das fôrmas); `malha_do_capitel(todas=True)` põe a linha do centro (intereixo − bw, torção 1/100) em toda
  célula sem fôrma, com a corrida estendida até a face, a primeira fôrma ou o eixo da nervura larga; a célula da faixa
  de borda só dá a linha que a atravessa; a nervura é T em toda a laje; o G11 da linha do centro usa o b dela.
- D-1940: o G7 só recebe a linha se fica a até `grelha_g11_fator_espessura`·h da face, ao longo dela (a linha do
  centro y = 51,314 ia por elo ao G7 da V219 a 0,80 m e levava 300 kN).
- Critério no catálogo; D-1941; testes com oráculo à mão.

**Efeito:** grelha da 06-TIPO da OBRA-8 com o critério, P8 289 → 290 e P9 191 → 218 kN (TQS 315 e 233); soma |E − T|
256 → 222 kN; reações por nó no P8 e no P9 a ±10 kN do .Lst do TQS.

**Pendências:** padrão 1 depois de conferir a laje lisa sem viga, o maciço da nervurada e a nervura partida K.3d5j
(30 testes caem ligado); linhas dentro de viga/pilar; faixas de borda da direita e de baixo da L501; canto do P8 ainda
−25 kN por piso.
