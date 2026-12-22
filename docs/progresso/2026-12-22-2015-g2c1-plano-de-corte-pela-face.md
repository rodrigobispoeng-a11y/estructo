## 22/12/2026 — G.2c1: plano de corte pela face, com a tesoura

**Item:** G.2c1 (docs/roadmap/22-g.md), thread «Criar plano de corte no Viewer 3D». Pedidos do Eng. Rodrigo de 22/12/2026.

**O que mudou.**
- Viewer 3D (HTML): saíram as barras deslizantes. A ferramenta Corte cria o plano na face tocada (`fonte/16a-planos-de-corte.js`),
  no eixo X, Y ou Z quando a face está a até 10° dele, senão paralelo à face. Até 6 planos. «Ver um pavimento» continua.
- Visualizador do programa: `estructo_ui/vista3d/planos_de_corte.py` com o mesmo comportamento. O botão Corte da janela 3D
  liga a ferramenta; a lista ganhou «Plano de corte pela face» e «Inverter plano». Os planos Z, X, Y e livre e as caixas
  continuam; Z, X e Y agora se arrastam direto, só o livre usa o manipulador que gira.
- Nos dois: concluído, some o plano e fica a tesoura; o clique nela acende. Delete apaga, Esc ou Enter conclui.
- Vários planos entram na vista salva como região com o título «Planos de corte» (o formato do arquivo não mudou).

**Prova.** `tests/test_viewer_plano_de_corte_22_12.py` e `tests/test_planos_de_corte_3d_22_12.py`. Viewer contra a main em 14
situações (`tools/viewer_desempenho/comparar.js`): 13 idênticas, 1 com um pixel diferente. Mudou o que era fixado em
`tests/test_vista3d_widget.py`: o plano concluído deixava um contorno (pedido de 10/11/2026), agora só a tesoura.
Capturas do programa: `tools/bench/capturar_planos_de_corte.py`.

**Pendências.** No Viewer, a face de um IFC da coordenação é lida do desenho: a ~40 m da câmera o ponto erra até ~3 cm.
Ok visual do Eng. Rodrigo.
