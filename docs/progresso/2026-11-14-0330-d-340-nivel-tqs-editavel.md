## 14/11/2026 — D-340 e D-342 respondidas; nível do TQS editável por parte

**Item:** fechamento da D-340 (P.7l1) e da D-342 (P.7b).

**O que mudou**
- D-340 confirmada pelo Eng. Rodrigo, que vai ajustar as camadas de uma vez depois. A correspondência parte → nível
  do TQS saiu da constante do exportador e virou campo de cada parte na configuração do DWG (`LayerDwg.nivel_tqs`,
  0 = sem nível), com o padrão em `config_dwg.NIVEL_TQS_PADRAO`, validação, sobreposição por edifício, exportar e
  importar (.DWGCFG) e a coluna «Nível TQS» na janela da configuração do DWG. `config_com_layerst` usa o nível da
  configuração.
- D-342 confirmada: código da folha `EST-<sigla>-<nº>`, editável nos critérios de pranchas.
- Teste novo `test_nivel_tqs_editavel_na_configuracao`; o `_cfg` do teste do DXF passa a declarar o nível 1 da face
  da viga (antes vinha da constante).

**EPS com linha contínua (pedido do Eng. Rodrigo, 14/11/2026 02h01 UTC):** a parte Cubeta › enchimento passa a
«Contínua» no estado fôrmas do esquema de plotagem padrão (era «Tracejada»), na tela e no DXF (tipo de linha
CONTINUOUS na BLOCOEPS). Continua configurável no arquivo de layers (.LAYER) e na configuração do DWG. Captura
`docs/capturas/P14b2-eps-continuo.png`.
