## 09/12/2026 — G14V.13: IFC da coordenação no viewer, cada um com mostrar, esconder, transparência e cor

Pedido do Eng. Rodrigo (09/12/2026): «Gerar viewer» exporta também os IFC da coordenação, escolhidos numa lista, e o
viewer deixa mexer em cada IFC à parte (mostrar, ocultar, transparência, cor…).

- Diálogo novo do «Gerar viewer» (`estructo_ui/janelas/opcoes_viewer.py`): as opções de antes (armaduras, IFC da
  estrutura, senha das pranchas) e a lista dos IFC federados no edifício, cada um com a cor da disciplina e o tamanho;
  vêm marcados os visíveis na vista 3D; arquivo ausente aparece e não dá para marcar. Botões grandes com símbolo
  («Marcar todos», «Nenhum», «Gerar viewer», «Cancelar»), como pede a thread «APARENCIA E BOTÕES».
- Domínio (`estructo/bim/viewer/coordenacao.py`): cada IFC vira uma camada lida pelo mesmo `ler_ifc` da vista 3D, na
  origem compartilhada do projeto. Malha soldada e quantizada em 16 bits na caixa da camada, vértices por eixo em
  diferenças, índices em diferenças com os bytes separados, gzip; arestas vivas (≥ 30°, a regra da vista 3D) calculadas
  no Estructo. Medido: IFC do edifício-exemplo com armaduras (2,8 MB, 1,43 milhão de triângulos) ocupa 0,71 MB no
  viewer (11,5 MB com os números crus) e abre em 1,5 s no Chromium.
- Viewer (`viewer.html`): ferramenta «Disciplinas» com um cartão por IFC: olho (mostrar/esconder), transparência,
  cor própria ou «cores do IFC», arestas, «Só este», e «Mostrar todos»/«Esconder todos». Os IFC respeitam a caixa de
  corte e não entram na escolha pelo toque (como na vista 3D). A aba «Projeto» lista as disciplinas do arquivo.
- A caixa de corte deixou de recortar o que passa da estrutura quando o eixo não está cortado (a arquitetura costuma
  ser maior que a estrutura).
- Limite do site (45 MB por arquivo): o diálogo avisa quando a soma dos .ifc marcados pode passar; ao publicar, viewer
  acima do limite não é enviado e a barra de estado diz o tamanho e o que tirar.
- Testes: `tests/test_viewer_coordenacao_09_12.py` (oráculos à mão: caixa 8 vértices, 12 triângulos, 12 arestas;
  quadrado plano 4 arestas, dobrado 90° 5, 10° 4; codificação ida e volta).
- Capturas: G14V13-* (diálogo claro/escuro, painel Disciplinas, ARQ laranja e HID escondido, «Só este», IFC grande).

Pendências: conferir com um IFC real de arquitetura do escritório (Revit) o tamanho e o tempo; a escolha pelo toque nos
elementos dos IFC (nome e classe) fica para uma fatia seguinte, se o Rodrigo quiser.
