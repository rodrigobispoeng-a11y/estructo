## 16/12/2026 — IU.F131b: cubetas juntas em qualquer zoom

Frente do modelador (60 FPS no zoom e no pan). O IU.F131 só juntava as cubetas quando as nervuras ficavam a 2,2 px ou
mais na tela (pixels idênticos); na janela real o LAZER da OBRA-7 fica a ~14 px/m, as nervuras a ~1,9 px, e a laje
voltava a se pintar cubeta por cubeta (sem ganho). O Eng. Rodrigo aceitou no cartão de 16/12 até 2 tons de diferença.

**O que mudou:** `cubetas_juntas.PIXELS_PADRAO = 0` (o limiar `PIXELS_SEM_TOQUE` vem dele; `ESTRUCTO_CUBETAS_PIXELS=2.2`
volta ao modo exato). Os testes de pixels idênticos do IU.F131 rodam no modo exato (fixture); teste novo
`test_padrao_junta_de_longe_com_ate_2_tons`: de perto e com a planta em poucos pixels as lajes ficam juntas, e a imagem
difere da das cubetas sozinhas em no máximo 2 tons e em menos de 1 % dos pixels.

**Medidas (janela real sob xvfb, `medir_modelador`, A/B × main, 2 rodadas):** repintura inteira 38,8/37,8 → 30,5/27,8;
pintura do zoom 19,3/17,9 → 14,0/13,4; pan 14,7/15,6 → 13,0/13,0; seleção 7,8/7,3 → 6,3/5,9 ms; comandos iguais.
Pixels (OBRA-7, 1150 × 650): no enquadramento 0 a 238 px diferem 1 tom; mais longe até 2 tons em ~0,4 a 10 mil px.

**Pendências:** 1º quadro do zoom 24–28 ms (o resto está no evento do zoom); refs do snap; apagar com o 3D à vista.
