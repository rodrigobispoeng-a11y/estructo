## 27/11/2026 — Pilar inclinado, fatia 2: rótulo no 3D e nota no detalhe

O Eng. Rodrigo aprovou a fatia 1 (PR #624, mesclado) às 23h53 de Cuiabá e escolheu, como próximo item, os pendentes da
D-576.

**O que mudou:**
- **3D.** `pilar_inclinado.rotulos_3d(edificio)` dá o texto «P1 40/20» e o ponto: à meia altura do eixo, ao lado da
  face, a 0,20 m dela, na direção perpendicular à inclinação. A `Vista3D` desenha um texto em billboard só para os
  pilares à mostra.
- **Detalhe.** `detalhe_inclinado.anotar` põe a nota abaixo do último croqui das seções, no nível «Cotas e textos»,
  com 2 mm de papel: «PILAR INCLINADO», «INCLINAÇÃO 7,59° COM A VERTICAL», «TOPO DESLOCADO DA BASE:» e «x = 80 cm».

**Testes:** `tests/test_pilar_inclinado.py`, com o oráculo à mão: o eixo em x = 0,40 a z = 3, e o rótulo a 0,10 + 0,20
m em y. Mais o texto da nota e o pilar vertical sem nota.

**Capturas:** `/mnt/project-files/estructo/pilar-inclinado/11-3d-com-rotulo.png` e `12-nota-no-detalhe.png`.

**Pendências:** os efeitos no nó pela grelha isolada (D-576). As formas L, U, T e poligonal inclinadas foram descartadas pelo Eng. Rodrigo em 27/11/2026, às 01h11: o inclinado é só retangular ou circular.
