## 10/12/2026 — G14V.13c: toque num elemento dos IFC da coordenação mostra nome e classe

- Pedido do Eng. Rodrigo (10/12): no viewer, tocar ou clicar num elemento de um IFC da coordenação mostra o nome e a
  classe IFC dele.
- `coordenacao.elementos_da_camada`: cada camada leva os elementos na ordem dos triângulos (classe, Name, tipo e classe
  do tipo), em JSON com gzip (Club House: 0,9 a 2,1 kB por IFC). `leitura_ifc.MalhaIFC` ganhou `tipo` e `classe_tipo`
  (IFC2x3 de instalações vem sem nome e como IfcFlowSegment; o tipo IfcPipeSegmentType «Tubos…» é que diz o que é).
- Viewer: ficha com disciplina, nome (ou o tipo, se o elemento não tem nome), «Tubo · IfcFlowSegment» e o quadro
  Nome / Classe IFC / Tipo / Classe do tipo / Modelo; só «Aproximar» (caixa de pelo menos 4 m em volta). O elemento
  escolhido fica na cor de seleção da estrutura, ou em azul num modelo de cor parecida (eletrodutos amarelos).
- Escolha: IFC opaco disputa com a estrutura pela profundidade; IFC transparente só é escolhido onde não há estrutura
  atrás. Medir continua só na estrutura.
- Achado e corrigido: com antialias, a borda de um elemento mistura as cores de id e dava o elemento errado (com os ids
  dos IFC, acima de 2²³, acontecia de verdade). O toque com os IFC vale o id que mais se repete num quadrado de 5 × 5 px.
- Capturas: docs/capturas/G14V13c-1 a 4 (Club House HID, ELE, EST).
- (pedido do Eng. Rodrigo, 10/12 01h25 UTC) Geometria na ficha: medida na própria malha (`geometria_da_malha`: planta
  pelo menor retângulo que cobre o contorno convexo, altura, volume pelo teorema da divergência só em malha fechada,
  cotas da base e do topo) e «Medidas do IFC» (`leitura_ifc.medidas_do_ifc`: comprimentos, áreas e volumes das
  propriedades e quantidades do elemento e do tipo, convertidos pela unidade do arquivo; o AltoQi grava em cm). Medida
  até 1 m em cm, volume pequeno em litros. Seleção em azul também nos modelos cinza (contraste melhor).
