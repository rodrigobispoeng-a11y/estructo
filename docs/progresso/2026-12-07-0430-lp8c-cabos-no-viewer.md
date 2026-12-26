## 07/12/2026 — LP.8c Cabos das lajes protendidas no viewer G14V

Item: LP.8c (frente «Lajes protendidas», thread «Mostrar os cabos protendidos no viewer»).

O que mudou:
- `estructo/bim/viewer/__init__.py` (`_cabos`): com «armaduras», o viewer leva os cabos de
  `exportar_ifc.cabos_do_edificio` (os mesmos do IFC e da «Vista espacial», geometria real, todas as ocorrências).
  Cordoalha = tubo com o diâmetro da capa de PEAD (15 mm) na cor da capa do VigaCalc; ponta da ativa para o macaco
  (90 cm) em aço nu; placas = instâncias do bloco da ancoragem (`ancoragem_3d.pecas_locais`), com o modelo uma vez
  por tipo e material e, por placa, só a origem e a direção (cada placa inteira custaria ~100 kB no arquivo).
- `viewer.html`: `ANGLE_instanced_arrays` para as placas (o shader faz P = o + (a·A + b·B + u·U)/100, a mesma base
  de `cabos_3d.base_em_pe`), pocket transparente como na vista 3D, «Mostrar os cabos de protensão» no grupo
  Armaduras, legenda da cordoalha, ficha «Cabo escolhido» / «Peça escolhida» e grupo «Protensão» por feixe na laje.
- Escolha de barra com o concreto transparente: a profundidade do concreto é limpa antes das barras no pick (antes,
  a barra dentro do concreto nunca era escolhida).
- `exportar_ifc.cabos_do_edificio` passa também as pontas para o macaco (o IFC continua sem elas).
- Diálogo «Gerar viewer»: a opção diz «Armaduras dos detalhes gerados e cabos das lajes protendidas».
- Testes: `tests/test_viewer_cabos_laje_07_12.py` (contagens, ponta de 0,90 m, placa por instância × vista 3D,
  resumo da ficha em retas 3-4-5).
- Tubos do viewer (barras e cabos) contínuos: um anel por vértice na bissetriz das dobras e referencial sem giro
  (transporte paralelo), 8 lados; antes cada trecho era um cilindro solto e as dobras pareciam quebras (pedido do
  Eng. Rodrigo, 07/12). Capturas com o perfil gravado a cada 10 cm, como o «Gerar todos».

Capturas: `docs/capturas/lp8c-viewer-cabos.png`, `lp8c-viewer-ancoragem.png`, `lp8c-viewer-ficha.png` (edifício-exemplo
com 4 + 4 cabos de 2 cordoalhas na L1).

Pendências: ok visual do Eng. Rodrigo.
