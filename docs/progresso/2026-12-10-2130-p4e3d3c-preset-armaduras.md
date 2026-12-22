## 10/12/2026 — P.4e3d3c: preset de render «Armaduras» (aço e concreto realistas)

Pedido do Eng. Rodrigo: estilo de render específico para armaduras, com textura de aço realista e concreto.

- `raytracing.PRESETS["armaduras"]`: estúdio de fundo branco (luz de área macia pela esquerda, preenchimento frio e
  recorte por trás, que acende as nervuras), concreto granular de fôrma; campos novos do `Preset`: `aco` (material
  único das barras) e `concreto_nas_pecas` (o concreto translúcido dos Ferros em 3D com a textura do preset e a
  opacidade da vista). `material_da_malha` concentra a escolha do material.
- Textura `estructo_ui/vista3d/texturas/aco_laminado` gerada por código (`tools/gerar_textura_aco.py`, ruído fractal
  periódico, semente fixa): carepa cinza-azulada, riscos de laminação e ~10 % de manchas leves de óxido.
- No preset Armaduras a cor por bitola não vale no render (todas as barras de aço real); nos outros presets nada muda.
- Testes: `tests/test_render_preset_armaduras.py`. Capturas `docs/capturas/P.4e3d3c-*.png` (processador, sem remover
  ruído: os pontos brilhantes somem com a placa NVIDIA e o removedor de ruído).
- Ajustes do Eng. Rodrigo (10/12/2026): «mais ferrugem / aço de obra» (óxido em ~40 % da área, do marrom escuro ao
  laranja, véu fino sobre a carepa); «concreto mais transparente» (`Preset.fator_opacidade_concreto` = 0,45 sobre a
  opacidade da vista); «um trecho com o aço exposto, sem concreto» (`Preset.trecho_exposto`: plano pelo alvo da
  câmera, perpendicular ao maior lado da peça, tira o concreto do lado + — no pilar, a parte de cima, como a espera
  antes da concretagem; `malhas_dos_prismas(corte_concreto=…)` recorta só o concreto, com a face cortada).
