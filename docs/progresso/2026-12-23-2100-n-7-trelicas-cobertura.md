## 23/12/2026 — N.7: treliças de cobertura paramétricas

- A biblioteca de objetos paramétricos ganhou a categoria «Treliças de cobertura», com 21 modelos: Pratt, Howe, Warren (com e
  sem montantes), Fink, belga, Polonceau, tesoura, X e K, em duas águas, uma água, banzos paralelos e arco.
- Parâmetros: vão, altura inicial e final, quantidade de montantes (ou de painéis), lados dos perfis quadrados, quantidade de
  treliças e a distância entre elas. A janela mostra a inclinação que resulta das alturas.
- A janela agora desenha o objeto escolhido com os valores da tela: a treliça de frente, os demais em isométrica.
- Uma parte da definição pode ter a forma «Treliça»; os modelos se copiam e se editam como os outros. No IFC, cada peça leva
  o papel dela (banzo, montante ou diagonal) no atributo «Peça».
- Botão «Treliça» na aba Volumetria: clicam-se os dois apoios, na planta ou no 3D, e só então a janela abre, com o vão e a
  direção prontos. Ela lembra a última treliça, e a prévia aparece entre os cliques.
- A janela pede a altura da base (vale para todo objeto paramétrico): acima do piso na planta, acima do ponto clicado
  no 3D.
- Escalar um grupo de volumetria não o desmonta mais: as cotas acompanham, em volta do ponto mais baixo do grupo.
- Revisor independente: reprovado na primeira rodada (teste do IFC com o módulo errado e a escala do grupo), corrigido com
  testes, junto com os achados médios e baixos.
- Testes: `tests/test_trelicas_cobertura_n7.py` (isostática e sinal das diagonais pelo método dos nós, volume à mão, IFC).
- Capturas: `docs/capturas/N7-trelicas-*.png` (`tools/bench/capturar_n7.py` e `capturar_n7_3d.py`). Hipóteses na D-2711.
