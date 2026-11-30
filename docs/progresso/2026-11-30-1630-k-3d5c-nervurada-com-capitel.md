## 30/11/2026 — K.3d5c: nervurada com capitel junto do pilar sem viga como o TQS (D-1072)

Frente de validação (R4 da ponte, CT-D4 parte 2), sequência do K.3d5b (#860) e do K.3d5b2 (#863).

- Leitura do .GRE do Piso 2 do EST-CT-D4-P2 (TQS V26): os P7–P9, dentro dos capitéis, têm o nó no centroide com
  barras rígidas e a ponta de 1 cm com I/40 sobre a inércia do capitel (I/1,6); cada barra leva o peso do volume
  dela (capitel 0,129 tf/m, nervura 0,092 tf/m).
- `analitico/grelha.py`: `_regra_do_centroide` (antes `_macica`) estende a D-1070 ao pilar com o centroide dentro de
  um capitel da nervurada.
- `cargas/somatorios.py`: o somatório guarda os vazios que descontou (`Somatorio.vazios`); `analitico/cargas.py`:
  `_sem_o_peso_dos_vazios` põe o PP da nervurada como maciça menos o peso de cada vazio nas barras em volta (faixa
  tributária centrada, até um intereixo). A resultante não muda; os outros casos seguem uniformes.
- Resultado no Piso 2 (PP): P7 152,3 kN (TQS 170,0), P8 133,6 (144,4), P9 148,5 (164,3); momentos da reação de
  (10,7; −9,3) para (−0,3; 1,3) no P7 (TQS (−0,1; 1,0)). No pórtico, |M| dos P7–P9 de 8–11 para 0,2–3,1 kN·m (TQS
  0,1–4,0). Tabela na D-1072.
- Testes: `tests/test_grelha_nervurada_capitel_k3d5c.py` (3, oráculos à mão: peso do vazio pelo prismatoide e
  repartição em quatro barras; apoio no centroide e ponta com 1/64; sem capitel segue o G11).
- L.10n4: o fixture `processada` de `tests/test_laje_lisa_nervurada.py` fica na grelha antiga (critério 0) até o ok
  (com a grelha nova o m− do capitel não cabe com barras de laje). K.3d5c2 [validação].

Pendências: K.3d5c2 (validação do L.10n4); K.3d5e (FZ dos internos 6–10 % abaixo, viga de borda T ao lado da
nervurada, inércia da nervura, apoio da laje no P3 e no P13); rodada da ponte depois do PR.
