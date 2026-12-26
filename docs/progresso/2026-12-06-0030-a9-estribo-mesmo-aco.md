## 06/12/2026 — A9 do CT-D4: estribo φ5 CA-60 com longitudinal CA-50 (18.4.3)

Achado A9 do CT-D4 (PR #967): no P7/P9, lance 3, o Estructo dava estribo φ5 CA-60 com longitudinal φ22 CA-50
(φt < φℓ/4 = 5,5 mm). A NBR 6118:2023, 18.4.3, só aceita φt < φℓ/4 (com s ≤ 90 000·φt²/(φℓ·fyk)) quando as duas
armaduras são do mesmo tipo de aço. `estribo_18_4_3` tinha `mesmo_aco=True` por padrão e nenhum chamador passava o aço
do estribo.

- `pilares.transversal.aco_do_estribo` (φ5 CA-60, demais CA-50, a HIPÓTESE do U.13b) e `estribo_18_4_3(mesmo_aco=None)`
  decide pela bitola do estribo contra o aço das longitudinais. O `estribo_do_lance` passa a recusar o φ5 com φℓ > 20
  mm em CA-50 e escolhe o φ6,3.
- Teste novo `tests/test_pilar_estribo_mesmo_aco.py` (oráculo à mão: φ22 → φ6,3; φ20 → φ5 sem alternativa; 204,5 mm
  na alternativa com mesmo aço). `test_pilar_transversal` declara `mesmo_aco=True` no caso da alternativa (o número
  do oráculo, 180 mm, não muda).
- Cálculo com oráculo: mescla sem ok visual (regra 10). Pilares com φℓ > 20 mm (φ22, φ25, φ32) e estribo φ5 passam a φ6,3.
