## 11/12/2026 — VI.10b3k (OBRA-2): negativo da VPROT101 no P29 (D-1932)

- Comparado com o caso VTN do TQS (caso 5 do FOR0001.RSX): o M− da V801 no P29 era −318/−338 × −353/−371 kN·m.
- Causa: o apoio da viga no pilar ia ao vértice do eixo que cai dentro do P29 (onde a V122 encosta, 13 cm antes do
  centro); o TQS põe o nó da viga na projeção do centro (nó 486). Agora a viga que atravessa o pilar em linha reta
  apoia na projeção do centro (`portico._centro_na_travessia`, D-1932).
- OBRA-2 VTN: P29 −358/−376 kN·m (+1,4 %); vão +336 × +348; P8 −212 × −231.
- Teste: `test_portico_travessia_centro_pilar_d1932.py` (oráculo à mão + nó 486 do .POR).
- Pendência: VI.10b3l, fluxo de laje na quina da V123 (20 × 1 kN) e circulação em volta do P29 (83 × 113 kN).
