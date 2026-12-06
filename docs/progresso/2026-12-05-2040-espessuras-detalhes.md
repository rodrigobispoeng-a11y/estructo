## 05/12/2026 — Espessuras de plotagem dos detalhamentos de armaduras

Pedido do Eng. Rodrigo (05/12/2026 20h23 Cuiabá, thread «ESTILO DE PLOTAGEM»), válido para todos os detalhamentos de
armaduras: textos e cotas impressos com 0,20 mm e ferros da cor 160 (camada FERRO) com 0,40 mm.

- `dxf_documento.espessura_do_nivel`: ferros da camada FERRO com lineweight 40 (era 35); barras e estribos na seção
  (FERROLONG) e o contorno continuam com 35.
- `saida_folha`: `ESPESSURA_FERRO_PDF` 0,38 → 0,40 e `ESPESSURA_PADRAO_PDF` (textos e cotas) 0,21 → 0,20; a regra
  do PDF virou `espessura_impressa_mm` / `espessura_impressa_do_nivel`, usada também pelo editor.
- Editor do detalhe no modo de plotagem (Ctrl+P): os traços seguem a mesma regra do PDF (antes, a pena genérica do
  nível na tabela de conversão, 0,18 mm) e os textos em Romans saem com 0,20 mm (título com a pena do título).

Testes: `tests/test_espessuras_detalhes_05_12.py` (3); `test_muro_estilo_p17m` atualizado para a regra nova (ferro 40).
Testes de folha, PDF, DXF e editor: 1403 passaram; os dois arquivos acima, 13.
Captura (antes à esquerda, depois à direita): `docs/capturas/espessuras-detalhes-plotagem.png` (P1=P4=P9, lances 7–8).
