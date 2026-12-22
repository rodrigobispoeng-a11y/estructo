## 11/12/2026 — VI.10b3o2 (OBRA-2, Cobertura, P9): braço rígido da viga contínua do lado da viga (D-1938)

- Topo do P9 My −18,0 × TQS −12,1 kN·m. A V108 atravessa o P9; o toco dela entre a V802 e o pilar (0,45 m) leva
  ~200 kN e os momentos das pontas dependem de centésimos de milímetro. No FOR0001.POR do TQS V26 o nó da viga contínua
  fica na projeção do centro do pilar e o braço rígido ao longo da viga é offset de cada barra (P9: 395/397 ±0,085,
  ligação 396 até o centro do pilar); em todas as 17 ligações de viga contínua do .POR é assim. O Estructo punha o
  braço inteiro do lado do pilar (D-1550, certo só para a viga que termina no pilar): a ponta do toco girava com o
  pilar, não com a viga.
- Critério `portico_p1_braco_viga_continua` (padrão 1, só com a P1 perpendicular): na ligação dividida pelas duas
  barras da mesma viga, a parte do braço ao longo da viga fica em cada barra.
- OBRA-2 VTN, antes → depois × TQS: P9 topo My −18,0 → −11,4 × −12,1, base −9,6 → −7,6 × −7,9; V107 na V802 −106,6 →
  −109,2 × −113,7; oeste ux 0,590 → 0,642 × 0,664 mm; 111 lances casados Σ|Δ| 150,5 → 136,5 kN·m.
- Teste com oráculo à mão: `tests/test_portico_p1_braco_viga_continua_d1938.py`.
- Pendência (VI.10b3o3): balanço no P1 (92,2 × 85,8 kN·m), P8 da VPROT101.
