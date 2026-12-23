## 23/12/2026 — VI.11e3n: nervurada bidirecional com furo como o TQS (D-2616, D-2617)

- A L5 do Piso 1 do EST-OP-LAJES saía impossível de dimensionar. Agora calcula e arma: moldura de quatro tiras maciças em volta do furo,
  nervuras cortadas dobradas na face dele, barras de cima nas tiras com tração em cima, negativos com as vizinhas.
- Grelha: 20 linhas iguais às do .GRE do TQS V25; cargas iguais em 3 casas. Aço: 20 trechos a até 0,7 % do FAP.
- Mínima da nervura com a largura média da alma (0,82 e 0,85 cm², antes 0,67 e 0,69).
- Furo fora do caso lido calcula com aviso; nenhuma barra de baixo entra nele.
- Laje importada do TQS com furo: antes era calculada sem o furo; agora com ele.
- 3D: a nervura cortada para no furo e as tiras são blocos.
- Ferramentas: `tools/bench/cargas_secao_grelha_tqs.py` (nova), `nervurada_uni_faixas_tqs.py` aceita a bidirecional,
  `linhas_secoes_grelha_tqs.py` tolera o arredondamento de 0,1 mm do .GRE.

Testes: `test_grelha_nervurada_bi_furo_d2616.py`, `test_laje_nervurada_bi_furo_aco_d2616.py`.

Pendências: ver o fim da D-2616 e da D-2617.

Placar do EST-OP-LAJES (V25), antes × depois: fora da meta 12 → 8 em 1.382; esforços 835 → 839 de 846 (P10 e P11, junto da L5). Aço e
reações iguais.

Revisão independente: o caso do TQS confere. Corrigidas quatro falhas em furos diferentes dele: tira ao lado de furo não retangular que
sumia, trecho maciço fora da moldura dividido com nervura cortada, linhas repetidas dentro da moldura quando a fôrma tira cubetas a mais
e cortante da tira de menos de 6 cm.
