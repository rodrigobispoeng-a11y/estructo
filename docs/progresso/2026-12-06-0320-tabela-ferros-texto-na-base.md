## 06/12/2026 — Tabela de ferros: texto apoiado na linha de base na tela

Pedido do Eng. Rodrigo (05/12/2026 23h13 Cuiabá, thread ESTILO DE PLOTAGEM): na tabela de ferros de todos os
elementos, conferir a distância entre os textos e a linha logo acima.

- Causa: na tela do editor (`VistaDocumento._textos_centrados`) o texto se apoiava pela altura da caixa da fonte, que
  inclui a descida das letras; o texto subia ~0,6 mm (letras de 2,5 mm) e encostava na linha de cima. O DXF e o PDF
  já põem a base na âncora (meio da base) e a geometria do modelo é centrada: base a 3,44 mm na faixa de 4,38 mm
  (vão de 0,94 mm em cima e embaixo) e 2,75 mm na linha de 3,5 mm (0,75 mm).
- Correção: a âncora pela linha de base (`TextoCad.linha_de_base`), também nas sobreposições. Vale para a tabela,
  o resumo e os textos dos ferros na tela, que agora ficam iguais ao DXF e ao PDF.
- Teste: `tests/test_tabela_ferros_base_tela_06_12.py` (falha antes, passa depois).
- Capturas: `/mnt/project-files/estructo/estilo-plotagem/tabela-ferros-tela-antes.png` e `-depois.png`.
