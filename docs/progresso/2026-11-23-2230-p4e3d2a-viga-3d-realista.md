## 23/11/2026 22h30 — P.4e3d2a: viga CA no 3D com ferro realista (frente «Detalhe de armadura em 3D», fatia 1)

Pedidos do Eng. Rodrigo (thread «Detalhe de armadura em 3D»): botão 3D em todo editor de armadura com os ferros
realistas (estribo com dobras e defasagem), barras alinhadas engarrafadas, dobras e diâmetros reais, modos de vista,
cor real ou por bitola com legenda, seções, elevação, caixa de vista, ocultar concreto, transparência, luz realista;
Manual de boas práticas como referência.

O que mudou:
- `estructo/colisao/realista.py`: estribo com ganchos de 135° (ponta máx(5øt; 5 cm), 9.4.6.1) e defasagem de um
  envolvente para o meio da distribuição; estribo de torção com o lado de cima sobreposto; engarrafamento 1:6 das
  barras retas do mesmo alinhamento (a menor encosta na maior, contato declarado).
- `estructo/colisao/viga_3d.py`: modelo 3D da viga pelo detalhe 2D (cortes da armação), guardado no documento
  (`aplicacao["modelo_3d"]`): barras na seção pela regra do arranjo, ganchos de 90° com as pernas, 2/4/6 ramos, aberto,
  em C, torção, pele, assento na dobra, recuos das pernas, caixas dos nós. `colocacao._viga` junta passiva e ativa.
- Sapata, alavanca e muro: estribos realistas na colocação (`colocacao.REALISTA`). Pilar e bloco ficam no anel (D-550
  item 6, fatia seguinte).
- Janela «Ferros em 3D»: painel Visualização (modo completa/parcial/nós, cor real ou por bitola com legenda, visível e
  opacidade de concreto, armadura e armadura ativa, criar seção, elevação, caixa de vista, isométrica); o editor passa
  as caixas dos nós.
- Renderer VTK: luz de estúdio (vtkLightKit), FXAA, aço com brilho especular e normais suaves; tubos com 24 lados e
  arcos a cada 7,5°.
- `tools/capturar.py`: capturas `armaduras_3d_viga` e a vista 3D comum colada pelo quadro fora da tela.

Testes: `test_armadura_3d_realista.py`, `test_armadura_3d_viga.py`, `test_armaduras_3d_visualizacao.py` (oráculos à mão
no próprio teste); `test_protensao_w8_3d.py` passa a contar a passiva junto. Só os testes do item (PR em rascunho).

Capturas: `docs/capturas/P4e3d2-viga-*.png`.

Pendências: ok visual do Eng. Rodrigo; D-550; pilar e bloco realistas; lajes, estaca, escada, cortina; grampos,
dobradas e furos da viga no 3D.

Ajustes de 23/11/2026 18h46–18h49 (Cuiabá), visual aprovado pelo Eng. Rodrigo:
- Alavanca: o 1º e o último estribo saem da dobra do gancho do topo (D-550, opção A; 7,0 → 11,5 cm no caso padrão);
  `test_aplicacao_alavanca` e `test_colisao_alavanca` atualizados pela decisão.
- Cubo de vistas (`estructo_ui/vista3d/cubo_vistas.py`) no canto superior direito de TODA vista 3D (edifício e ferros
  em 3D), no lugar do marcador de eixos: face = ortogonal de frente, aresta/vértice = perspectiva na diagonal.
- Botão «Enquadrar» na janela dos ferros em 3D.
