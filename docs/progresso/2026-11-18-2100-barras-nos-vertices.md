## 18/11/2026 — Barra em cada vértice dos estribos de 4 e 6 ramos (casos de vigas)

- `armar_viga`: com 4 ou 6 ramos, n ≥ ramos em cima e embaixo, com a bitola de menor consumo entre φℓ e 10 mm
  (D-412); as barras que vão aos apoios e as longas do negativo cobrem os vértices.
- `cortes`: barras da 1ª camada nos ramos dos estribos entrelaçados.
- Teste `test_vigas_barras_vertices.py` (oráculo à mão: 3 ø 16 → 5 ø 12.5 com 4 ramos, posições nos ramos).
- Captura: `/mnt/project-files/estructo/fatia-viga-continua/ramos/V1-vertices.png`.
- Corte: a barra do ramo interno encosta por dentro do canto do estribo daquele ramo, como nas quinas, e não sobre
  a linha do ramo (pedido do Eng. Rodrigo, 18/11/2026). Captura `ramos/V1-vertices-2.png`.
- Pilar nascendo (D-410): arranque do pilar em dois ferros em L dentro da viga (exemplo P109 do escritório), só
  representativo; teste no `test_vigas_pilar_nascendo.py`. Captura `pilar-nascendo/V1-P3-arranque.png`.
