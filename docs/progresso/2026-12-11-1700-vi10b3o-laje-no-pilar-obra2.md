## 11/12/2026 — VI.10b3o (OBRA-2, Cobertura, bloco oeste): laje no pilar antes da viga por padrão (D-1937)

- Os pilares da borda x = 23,83 do bloco oeste recebiam da grelha momentos diferentes dos do TQS (P19 My 9,9 × 12,5,
  P25 20,6 × 13,7, P42 Mx 28,9 × 17,3 kN·m). No FOR0004M.GRE do TQS V26 a linha de laje que chega à face do pilar
  para ali e vai por RIGID a uma mola própria (P19: barras 3139/3140, nó 2771), a regra da D-1972, que estava
  desligada.
- Conferência no .GRE: OBRA-2 Cobertura 34 dos 37 apoios novos com a mola de laje do TQS; OBRA-1 Superior 13 de 15.
- `grelha_laje_no_pilar_antes_da_viga` passa a 1 no catálogo (D-1937).
- OBRA-2 VTN, antes → depois × TQS: oeste ux 0,505 → 0,589 × 0,664, uy −1,074 → −1,041 × −0,957 mm, rz 5,66 → 6,58 ×
  6,24·10⁻⁵; topo do P19 My 8,1 → 12,0 × 13,3, P32 9,2 → 13,3 × 14,6 kN·m; P29 −356/−375 → −355/−374 × −353/−371.
  `validar_obra` (sem aço): OBRA-2 756 → 734 grandezas fora, OBRA-9 (R02) 744 → 734, nenhum grupo pior nas duas.
- Testes: padrão do catálogo em `test_vi_ligacao_p1_d1972.py`, cunha apoiada na G11 em `test_grelha_borda_ligada_t10.py`;
  os seis com oráculo da D-91 fixam o critério em 0 (oráculos sem mudança).
- Pendência (VI.10b3o2): ux 0,59 × 0,66, maior parte no P9 (M− da V107 na V802 −106,6 × −113,7 kN·m → torção da V802
  → V108 no P9). Scripts na nuvem: privado/VI10/C3/b3o/.
