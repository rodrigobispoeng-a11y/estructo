## 13/12/2026 — IU.F85 Planta pela placa de vídeo: mouse e camada

Retorno do Eng. Rodrigo no notebook depois do IU.F84 (#1568): a troca de pavimento voltou, mas «o brilho de seleção não
funciona», «o Mover não deixa o elemento preso ao cursor» e «a caixa de seleção só aparece no primeiro quadrante a
partir da origem».

Causas (só com a placa ligada):
1. `PintorPlaca` troca a vista do canvas por um `QOpenGLWidget`, que nasce sem rastrear o mouse. Sem rastreio, o Qt só
   entrega o movimento com botão apertado: a pré-seleção (brilho), o Mover flutuante e o marcador do snap não recebiam
   o cursor. Os testes da placa usavam QTest.mouseMove, que entrega o evento mesmo sem rastreio. Correção: a vista nova
   herda o rastreio da antiga.
2. `PintorPlaca._pintar_camada` chamava a pintura da camada com a transformação da cena ainda no pintor (posta para o
   drawForeground); o recorte da camada, em pixels da tela, virava o retângulo (0, 0)–(largura, altura) em metros da
   cena, e a caixa de seleção, os contornos do Mover etc. só apareciam em x > 0, y > 0. Correção: transformação zerada
   em volta da pintura da camada.

Testes: `tests/test_placa_mouse_camada.py` (processo filho xvfb + xcb): a vista da placa rastreia o mouse; caixa de
seleção arrastada para os quatro lados com a origem no meio da tela muda os mesmos pixels que sem a placa (até 3 %).
Os dois falham na main. Testes da placa, M2b, pré-aquecimento e modelador passam.
