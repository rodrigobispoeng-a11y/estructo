## 27/11/2026 — Q.6g Fendilhamento conferido com a pele e ligado à Central

O que mudou:
- `fendilhamento.conferir(bloco, fends, as_face)`: faces que o prisma alcança, zona de 0,1·b a b, pele dessas faces
  na zona e o As de estribos que falta (hipóteses da D-654, pela decisão «conferir primeiro» da D-652).
- `calculo.calcular_bloco`: no bloco com vários pilares, cada combinação ELU leva `fendilhamento` (a conferência),
  calculado antes da treliça e sem depender dela (o bloco flexível costuma não ter treliça). A pele vem de
  `complementares.pele_do_bloco`, só pela geometria.
- Central: BLO-20 (aviso) com o maior As de estribos horizontais que a pele não cobre.

Testes (`tests/test_blocos_fendilhamento.py`), à mão: bloco estreito com pele de 5 cm²/m cobre os 4,60 cm² em x
(2·5·0,48 = 4,80); com 2 cm²/m faltam 2,68 cm²; em y nenhuma face, 4,93 cm² de estribos; bloco largo dá BLO-20 com
5,75 cm².

Pendências: D-654 aberta; desenhar os estribos horizontais sob o pilar no detalhe quando o BLO-20 sair (fica para a
fatia de armação do bloco flexível).
