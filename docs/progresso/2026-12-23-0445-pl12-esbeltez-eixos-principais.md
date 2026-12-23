## 23/12/2026 — PL.12: λ dos relatórios de pilares pelos eixos principais

- **O que mudou:** λx e λy dos relatórios nas seções com produto de inércia (L, poligonal girado) são os dos eixos
  principais, com x no de menor inércia e o maior dos dois ℓe (`calculadora.esbeltez_do_lance`). Nenhum dimensionamento
  mudou: a 2ª ordem do método geral já usava o menor raio de giração principal (`esbeltez_minima`).
- **Oráculo:** L de 40 × 40 × 15 à mão (36,63 e 22,03) e PILAR.REP do TQS (36,6 e 22,0).
- **Pendências:** PL.11.
