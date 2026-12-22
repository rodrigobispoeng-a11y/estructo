## 11/12/2026 — VI.10b3o3 (OBRA-2, Cobertura, P1): viga desenhada até dentro do pilar retangular deforma até a face menos 0,3·h (D-2030)

- Topo do P1 92,2 × TQS 85,8 kN·m. A V135 (h 0,96) chega ao P1 desenhada só 0,095 dentro da face; o Estructo parava
  ali. No FOR0001.POR do TQS V26 a barra vai até a face + 0,3·h (26,185) e a P1 a leva ao centro, a regra da D-1554,
  que o Estructo aplicava só ao pilar poligonal.
- Sem código nem critério próprio: é a regra da D-2043 (ponta dentro, `portico_trecho_rigido_ponta_dentro_retangular`)
  e da D-1968 (na face), que entraram na main em paralelo; a D-2030 fica como conferência no TQS V26.
- Pontas deformáveis × .POR a menos de 5 mm: OBRA-2 124 → 140 de 150, OBRA-1 136 → 146 de 149, OBRA-9 78 → 84 de 121.
- OBRA-2 VTN: P1 92,2 → 88,0 × 85,8; 111 lances Σ|Δ| 136,5 → 129,0 kN·m, fora de 5 % 86 → 80; P8 da VPROT101 233,9 →
  226,2 × 231,3 (a geometria dela agora é a do .POR; antes batia por compensação).
- Teste com oráculo à mão: `tests/test_portico_trecho_alem_do_desenho_d2030.py`.
- Pendência (VI.10b3o4): a grelha também para a V135 no ponto desenhado (apoio e encontro com a V104); V102 no P2.
