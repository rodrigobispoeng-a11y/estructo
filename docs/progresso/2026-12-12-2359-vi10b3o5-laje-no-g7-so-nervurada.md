## 12/12/2026 — VI.10b3o5 (OBRA-2, Cobertura): laje junto do eixo da viga vai ao G7 só na nervurada (D-2032)

- A main piorou a Cobertura da OBRA-2 depois da VI.10b3o4 (Σ|Δ| 129,6 → 211,5 kN·m, P42 12,9 → 20,2 × 6,4); a
  bisseção achou o #1468 (D-1940), que levava ao G7 da viga a linha de laje maciça junto do eixo dela.
- No .GRE do TQS V26 a maciça tem mola própria nesses nós (OBRA-2 7 de 7, OBRA-1 3 de 3); só a nervurada da OBRA-8 vai
  ao G7. `grelha_laje_no_g7_da_viga`: 1 (padrão) = só nervurada, 2 = todas as lajes, 0 = nunca.
- Medição: o topo do lance comparado na seção do dimensionamento (com a carga das molas de laje posta em x = L), não na
  ponta da barra. P42 6,4 × 6,4, P29 19,8 × 20,0, P2 17,1 × 16,8 kN·m. OBRA-2 Σ|Δ| 143,7 → 55,1, fora 92 → 41; OBRA-1
  51,3 → 46,2; OBRA-8 sem mudança.
- Testes: `tests/test_grelha_laje_no_g7_macica_d2032.py` (oráculos à mão); os da D-1940 ligam o valor 2.
