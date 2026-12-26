## 14/12/2026 — AT.2c engastamento parcial das vigas na grelha por momento imposto

A rodada AT.2b no TQS V26 mostrou que a grelha do TQS não usa mola na articulação nem no «Engastamento parcial de
vigas» (ENGVIG do CRITGRE). Em cada ponta da viga apoiada, M = f·M_el, com M_el o da grelha toda contínua (D-2295).
O pórtico já bate com o TQS a 2 % (My no P2 da F05: +1,484 | −1,435 × +1,479 | −1,414).

O que mudou:
- `BarraAnalitica.momento_imposto_i/j` (fora do hash quando vazio); `snapshot._com_momento_imposto` faz a 2.ª passada,
  com a ponta rotulada e o par ±f·M_el.
- Grelha: `engaste_parcial_nos_pilares` (critério `grelha_engaste_parcial_vigas`, 1 de fábrica, lido do CRITGRE na
  importação); no apoio, a articulação em trecho usa o mesmo mecanismo com o fator dela.

Testes: `tests/test_grelha_momento_imposto_at2c.py` (oráculo à mão da viga engastada com momento imposto, a regra
f × elástico na grelha do pavimento e o balanço); 404 testes das grelhas passam.

Pendência: conferir no notebook a EST-ART-F05 importada (o TQS dá −2,070 | −1,151 na grelha).
