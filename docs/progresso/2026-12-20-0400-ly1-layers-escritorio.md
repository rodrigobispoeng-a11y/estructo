## 20/12/2026 — LY.1 Layers do DXF das plantas no modelo do escritório

- **Pedido:** o Eng. Rodrigo mandou o «LAYERS-DXF.dxf» e pediu as layers do DXF exatamente como nele (nomes, cores,
  espessura), como padrão.
- **Modelo:** 78 layers, todas com espessura «Padrão» (lineweight −3, a pena sai pela CTB); só a tabela de layers e os
  tipos de linha foram copiados (`tools/extrair_layers_escritorio.py` → `estructo/desenho/dados/layers-escritorio.json`);
  o desenho do modelo não vem para o repositório.
- **O que mudou:** `layers_escritorio.aplicar` leva o DXF da planta para as layers do modelo (tabela na ordem dele,
  entidades BYLAYER, também dentro dos blocos); `planta_dxf.gravar(..., layers_escritorio=True)` e
  `exportar_planta_formas(..., layers_escritorio=True)` no «Planta de fôrmas em DXF» e no pacote da ponte; a emissão
  aplica no DXF da folha de planta depois de montar o PDF. O DXF interno (PDF, tela das folhas) não muda.
- **Antes:** PILAR-CONTORNO cor 1 0,50 mm, VIGA-FACE cor 2 0,35 mm, LAJE-TITULO cor 3 0,25 mm... (ou as do LAYERST.DAT).
- **Teste:** `tests/test_layers_escritorio_dxf.py` (oráculo: a tabela do modelo copiada à mão no teste).
- **Captura:** `tools/bench/captura_layers_escritorio.py` (planta do exemplo como no CAD e as tabelas lado a lado).
- **Pendências:** hipóteses da D-2390 (escada, eixo da viga, arquitetura...); o DXF das folhas de armadura já usa as
  layers do escritório (TEXTARM, FERRO...) mas não recebe a tabela inteira do modelo.
