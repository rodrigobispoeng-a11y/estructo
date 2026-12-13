## 11/12/2026 — VI.10b3o4 (OBRA-2, Cobertura): apoio da grelha na face menos 0,3·h, além do ponto desenhado (D-2031)

- A grelha apoiava a V135 no ponto desenhado dentro do P1 (0,095 da face); no FOR0004M.GRE do TQS V26 a barra vai até a
  face + 0,3·h e a mola G7 fica ali. Mesma regra nas pontas desenhadas até a face (V102 no P1 e no P2) e além do centro
  (V103 no P2), com a altura da viga (não a do trecho).
- Critério `grelha_apoio_alem_do_desenho` (padrão 1); ponta fora da face (D-1223) segue no desenho.
- Apoios G7 a menos de 5 mm do .GRE: OBRA-2 168 → 186 de 188, OBRA-1 133 → 145 de 155, OBRA-9 R02 130 → 138 de 152.
- OBRA-2 VTN: P1 92,1 → 89,7 × 85,8 kN·m; 111 lances Σ|Δ| 136,0 → 132,1, fora de 5 % 86 → 85. Com a D-2030: P1 85,7 × 85,8, Σ|Δ| 126,7, fora 77.
- Fila VI.10b3o5: P29 e P2 no topo da Cobertura abaixo do TQS; P42 acima.
- Teste com oráculo à mão: `tests/test_grelha_apoio_alem_do_desenho_d2031.py`.
