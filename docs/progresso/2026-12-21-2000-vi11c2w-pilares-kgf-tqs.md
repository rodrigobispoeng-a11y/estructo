## 21/12/2026 — VI.11c2w Pilares em kgf/cm² como o TQS (D-2431)

- Critério `pilares_materiais_kgf_tqs` (sim): fck do lance, aço das barras do arranjo e fywk do cortante convertidos
  como o TQS (× 0,980665); o arranque para a fundação leva o fyk da categoria (`fyk_da_categoria`), senão o bloco não
  acha o η1 (o B4 da obra-padrão perdia o MBT).
- Obra-padrão: P7/P8/P9 l1 de −2 % para ≤ 0,3 %; aço até 1 % 506 → 509/536. Geometria: P6 l2 −2,2 → −0,3 %, P3 l5
  +3,3 → +5,5 % (fila VI.11c2x).
- Testes vizinhos (340 arquivos de pilares, blocos e relatórios): 3 módulos escritos com a classe presos com
  `pilares_materiais_classe_antes_d2431`, sem mudar oráculo.
