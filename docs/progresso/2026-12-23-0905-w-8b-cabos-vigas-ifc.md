## 23/12/2026 — W.8b: cabos das vigas protendidas no IFC

- Antes: com «armaduras», a cordoalha da viga saía no IFC como `IfcReinforcingBar` «cordoalha1 ø12,7», sem as placas.
  Só as lajes protendidas tinham `IfcTendon` (LP.8).
- Agora: uma `IfcTendon` por cordoalha (STRAND, CP 190 RB, Ø 12,7, capa de PEAD) e uma `IfcTendonAnchor` por placa, com o
  mesmo bloco realista das lajes, em pé ou deitada como no detalhe, na face da viga. Vale também para a viga de vários
  trechos em planta e para o IFC embutido no viewer.
- Atributos do cálculo gravados no detalhe: P0 médio por cordoalha, μ e encunhamento. Detalhe gerado antes desta data
  sai sem esses três valores (refazer o detalhe os preenche).
- Correção que vale também para a passiva: a viga lançada da direita para a esquerda (ou de cima para baixo) tinha as
  barras e os cabos espelhados no IFC e no viewer, porque o encaixe pela caixa não distingue 0° de 180°. Agora vale o
  sentido do lançamento.
- O GlobalId das barras encaixadas pela caixa (vigas, muros, alavancas) muda uma vez: a chave ganhou a ocorrência do
  pavimento, que antes se repetia no pavimento-tipo.
- Trechos do cabo menores que 5 cm são juntados no IFC: com milímetros, o leitor falhava em montar o tubo.
- Testes: `tests/test_cabos_vigas_ifc_w8b.py`, com a posição à mão no mundo, as placas contra a vista «Ferros em 3D» e a
  viga girada, invertida e com apoio interno assimétrico.
- Pendência: no viewer, a cordoalha da viga continua desenhada como barra e sem as placas (as das lajes têm).
