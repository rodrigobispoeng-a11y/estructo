## 11/12/2026 — VI.10b3n (OBRA-2, Cobertura): deriva sob as verticais como o TQS (D-1935, D-1936)

- A Cobertura da OBRA-2 são dois blocos sem viga entre si; o ajuste de corpo rígido passou a ser por bloco.
- D-1935: a ligação P1 do TQS é perpendicular à viga e a rotação dela passa pela torção (barras 508/509 do P19 e 542
  do P23 no .POR). Ao longo da viga (D-997), o cortante da viga flete a ligação e gira o nó da viga sempre para o mesmo
  lado: momento espúrio nos pilares e deriva. Critério `portico_p1_perpendicular` (padrão 1) em `solver/snapshot.py`.
- D-1936: no Modelo IV a inércia lateral das vigas com laje é o P16 em m⁴ fixos (10 m⁴ no .POR), não o P16 × a da
  seção; `portico_inercia_lateral_vigas` ganhou o modo 3 e o modo 2 (padrão) leva o IV a ele.
- OBRA-2 VTN, Estructo antes → depois × TQS: leste ux 0,29 → 0,37 × 0,38, uy 0,04 → 0,52 × 0,52 mm, rz 2,36 → 2,70 ×
  2,65·10⁻⁵, resíduo 0,157 → 0,003 × 0,003; oeste ux 0,41 → 0,51 × 0,66, uy −1,31 → −1,07 × −0,96, rz 4,45 → 5,66 ×
  6,24·10⁻⁵. Corpo rígido do andar inteiro (medida da VI.10b3m): ux 0,39 → 0,48 × 0,54, uy −0,54 → −0,23 × −0,18,
  rz 4,7 → 5,5 × 5,8·10⁻⁵. VPROT101: P29 −368/−385 → −356/−375 × −353/−371; vão +345 → +340 × +348; P8 −216 → −236 ×
  −231 kN·m.
- OBRA-9 (Modelo VI, conferência independente): Superior ux −1,75 → −1,49 × −1,44 mm, Cobertura −4,07 → −3,38 × −3,15.
- Testes: `tests/test_portico_p1_perpendicular_d1935.py` (6, trabalhos virtuais à mão). Os testes do P16 como
  multiplicador (`test_portico_espacial`) e da D-1970 (oráculo da ligação ao longo da viga) fixam a regra antiga pelo
  critério; os oráculos não mudaram.
- Pendências (VI.10b3o): bloco oeste ux 0,51 × 0,66 — momentos nos pilares da borda x = 23,83 (P19/P32/P25: momento da
  reação da laje 9,9 × 12,5 kN·m no P19), V108 no P9 (My −17,8 × −12,1) e balanço no P1 (Mx 91,6 × 85,8). Scripts na
  nuvem: privado/VI10/C3/b3n/.
