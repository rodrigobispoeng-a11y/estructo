## 26/12/2026 — revisão do código: janelas abertas acompanham o tema, o projeto e o modelo

Achados da leitura linha a linha, reproduzidos com teste antes da correção:

- Trocar o tema ou a preferência de fundo só chegava à vista principal. Agora as janelas 3D e as vistas 3D dos editores abertas
  acompanham. O modelo analítico e os esforços mantêm a escolha do botão de fundo deles, com a cor do tema novo; no Detalhe BIM
  o fundo novo aparece quando o estilo sai.
- Diagramas da viga, visualizador de grelha e lajes protendidas continuavam abertos com a obra anterior depois de abrir outro
  projeto. Agora fecham com o edifício deles, e também ao fechar o programa.
- Modelo analítico: trocar de modelo voltava ao primeiro caso de carga e deixava escolhido o elemento do modelo anterior;
  «Ocultar» deixava na tela os nós do elemento oculto. O caso escolhido agora continua, se o modelo novo também o tem.

Fora desta entrega: a estabilidade global e o pórtico não linear, que são relatórios do cálculo feito, continuam abertos.

Testes: `tests/test_janelas_de_antes_26_12.py`.
