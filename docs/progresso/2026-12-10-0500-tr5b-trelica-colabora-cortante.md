## 10/12/2026 — TR.5b: a treliça colabora no cortante das treliçadas (D-1451)

- `lajes.trelicada`: onde V > VRd1, as diagonais da treliça entram como armadura transversal (VRd3 = Vc + Vsw,
  19.4.2/17.4.2.2, limitado a VRd2) quando o banzo superior atende à «Tolerância da LN» do TQS (positivo: até a LN +
  tolerância·h; negativo: na face de cima). `cortantes_e_momentos` traz o momento na estação do V máximo.
- Critério novo `lajes_trelicada_tolerancia_ln` (10 %, hipótese) e `ParametrosLaje.trelicada_tolerancia_ln`.
- Teste `tests/test_trelicada_cortante_trelica_tr5b.py` com oráculo à mão.
- Censo nas 7 obras: 22 lajes acima do VRd1 → 3 (OBRA-11 L111, OBRA-9 L210, OBRA-10 L202).
- Pendências: valor da tolerância no TQS do escritório; as 3 restantes contra o .RSX do TQS.
