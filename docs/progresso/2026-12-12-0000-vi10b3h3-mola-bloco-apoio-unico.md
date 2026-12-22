## 11/12/2026 — VI.10b3h3 Mola «ELA» do bloco de vários pilares no apoio único (D-1858)

- Item: VI.10b3h3 (OBRA-8 00-TOPO-FUND; D-1854 aberta para 2+ pilares; «Aberto» da D-1964). Refeita sobre a D-1964
  (#1391), que já monta o apoio único do bloco; substitui o #1340, que tinha um nó próprio do bloco.
- Achado: no FOR0001.POR o nó do bloco de dois pilares tem UZ = «ELA TZ» do bloco inteiro (nó 5 do 0013: 331 600 tf/m;
  recalque no caso 13 = ΣN/k). O apoio único da D-1964 ficava com a base do primeiro pilar, presa em Z.
- Mudança: `BlocoEstacas.mola_vertical` (importação, `_blocos`, só com 2+ pilares); `portico.blocos_com_varios_pilares`
  põe o k no UZ do apoio único.
- Testes: `tests/test_portico_bloco_com_mola_d1858.py` (6: importação, vínculo do .POR, recalque e ações à mão,
  critério desligado, sem ELA); D-1854 com o aviso novo; D-1964 passa.
- Pendências: bloco com DFS (0014: nó do bloco 1,30 m abaixo das bases no .POR); P8/P9 e P5 com normal diferente do TQS.
