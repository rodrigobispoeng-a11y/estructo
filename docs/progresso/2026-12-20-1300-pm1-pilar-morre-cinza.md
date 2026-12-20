# 20/12/2026 13h00 UTC — Pilar que morre cinza escuro também com o LAYERST

Pedido do Eng. Rodrigo (foto da obra real): «Altere a cor da hachura dos pilares que morrem para um cinza escuro»
(P1/P7/P8 saíam pretos). A regra do PDF (cinza #727272 do critério, 10/12) só reconhecia a layer
«PILAR-PREENCHIMENTO»; com o LAYERST do escritório (ou a layer renomeada nas configurações) a hachura sólida ia preta.

- `planta_dxf.gravar` grava no cabeçalho (`ESTRUCTO_PILAR_MORRE`) o nome da layer do preenchimento do pilar;
  `dxf_da_folha_planta` leva a variável à folha; `_configurar` pinta essa layer de cinza.
- Teste: tests/test_pilar_morre_cinza_layerst_20_12.py (falha sem a correção). Captura: docs/capturas/pm-1-pilar-morre-cinza.png.
