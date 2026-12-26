## 07/12/2026 — Emissão de obra real × Estructo: ferramentas no lote de obras

- `tools/emitir_obra.py`: a vista 3D não carrega na emissão sem tela. Na OBRA-2 um contorno que não triangula
  (`triangulacao._cortar_orelhas`) derrubava a rodada logo depois da importação; o defeito da vista fica como achado.
- `tools/comparar_emissao.py`: reconhece também os nomes de arquivo do Estructo antes do código do escritório
  (`EST-PE-TER-22_Det_armadura_das_vigas`), ignora acentos, procura os PDF da entrega em subpastas e grava um
  `LADO-A-LADO.pdf` com todas as comparações na ordem dos tipos, para a revisão da obra inteira de uma vez.
- Teste: `tests/test_comparar_emissao_07_12.py` (18 casos).
- Os pacotes, as saídas e as comparações das obras ficam só no material privado.
