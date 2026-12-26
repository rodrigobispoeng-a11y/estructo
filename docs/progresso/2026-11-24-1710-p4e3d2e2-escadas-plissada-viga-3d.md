## 24/11/2026 17h10 UTC — P.4e3d2e2: escadas plissada, espinha de peixe e balanço no 3D

- `colocacao.barras_plissada`: pontas, estribos de espelho e de piso (fechados no plano do corte), transversais das
  dobras e dos patamares, pela geometria da rotina (`escada_plissada.armar`, D-542); famílias lado a lado na largura
  (`_ys_familias`); concreto = o contorno da rotina. Os 6 casos da rotina sem conflito.
- `colocacao.barras_escada_viga`: viga inclinada (barras da lisa com h = h_v, estribos perpendiculares ao eixo, por
  fora das barras), negativa e distribuição de cada degrau; concreto em sólidos convexos (fatias verticais da viga,
  apoios, degraus), porque o cobrimento só desconta a face encostada num vizinho convexo.
- Espinha sem espelho: só o achado do reforço (D-554 item 7). Balanço e espinha com degrau maciço: conflitos reais do
  arranjo (D-554 itens 12 a 15), inclusive a principal da viga no balanço com viga sob o 1º degrau fora do concreto
  (erro do 2D).
- Testes: `tests/test_armadura_3d_escada.py` (oráculos à mão). Capturas: `docs/capturas/P.4e3d2e-{pli,esp,bal}*.png`.
- 16h55 UTC: D-554 item 15 decidido (Eng. Rodrigo, «pode fazer»): principal da viga no balanço com viga sob o 1º degrau pela linha do fundo, no 2D e no 3D; teste em `test_escada_viga_d543.py`.
