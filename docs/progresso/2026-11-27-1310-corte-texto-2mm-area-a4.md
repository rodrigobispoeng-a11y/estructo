## 27/11/2026 13h10 (Cuiabá) — Corte com texto de 2 mm, área do corte até A4, planta refeita na escala da folha

Pedidos do Eng. Rodrigo (12h50–12h59): «para o corte, a escala deve ser de tal forma que os textos tenham pelo menos
2 mm impresso»; «na planta de fôrmas, alterar a escala na folha, aumentar também os textos de forma proporcional»;
«ajuste o espaço reservado, não superior a uma folha A4».

- `planta_folha`: `menor_texto_mm`, `escala_do_corte` (texto/N ≥ mínimo), `area_do_corte` (até A4, em pé ou deitada),
  `trocar_escala` (escala da vista + desenho refeito numa ação só), `trocar_dxf(..., escala)`.
- `Folha.area_corte`: a área do corte ajustada na folha; `papel_da_folha` usa ela no lugar dos critérios.
- `gerar_folhas`: o corte vai primeiro (a área pode crescer), a planta depois; a planta que não cabe é refeita em cada
  escala tentada; folha existente volta em `alteradas`. Critério novo `texto_minimo_corte` (2 mm).
- Tela: trocar a escala da planta na aba da folha refaz a planta (`AbaFolha.refazer_planta`); o Emitir refaz na escala
  da vista.
- Testes: `tests/test_escala_texto_planta_corte_27_11.py` (oráculos à mão no cabeçalho).
- Capturas: `docs/capturas/emissao-30-corte-area-ajustada.png`, `emissao-31-planta-1-100-textos.png`,
  `emissao-32-pdf-corte-area-ajustada.png`.

Pendências: D-645 (hipóteses de escala e da área).

13h15: «diminua os espaços horizontais do corte esquemático»: nomes a 2,5 m do prédio (antes 7,1 m) e a linha dos níveis
a 1,5 m (antes 4,9 m); vale para o corte dos Dados do edifício e o da folha. Captura
`docs/capturas/emissao-33-corte-espacos-menores.png`.
