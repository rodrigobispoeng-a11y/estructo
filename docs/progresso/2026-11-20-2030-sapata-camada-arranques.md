## 20/11/2026 — Sapatas: malha de maior momento por baixo, arranques tracejados, hachura e cotas dos croquis

Pedidos do Eng. Rodrigo de 20/11/2026 (15h53 a 15h55 Cuiabá), thread «Fluxo completo sapatas».

- D-423 decidida: a direção de maior momento por metro vai por baixo (x no empate). Motor do SapataCalc com
  `materials.outer_layer` (padrão x); `motor.camada_externa` e `motor.calcular`; `SapataDados.camada_externa` no
  detalhe, na gravação, no corte e na colocação 3D. A S1 da fatia (pilar 50 × 20) passa a ter y por baixo.
- Hachura do pilar desenhada antes do contorno (sapata e viga alavanca): fica por baixo da linha.
- Arranques num nível próprio, «Arranques dos pilares (tracejada longa TQS)» (212, ESTILO_TQS_0001, camada FERROLONG),
  como na prancha 006; `comparar_dxf.NIVEIS_SAPATA` com o 212.
- Cotas das pernas nos croquis afastadas da linha do ferro (meia largura do texto + 0,6 da altura).
- Corte pelo pilar sem a linha do topo da sapata no trecho do pilar (peça monolítica; fora do modo SapataCalc).

Testes: `tests/test_sapata_camada_externa.py` (6), mais os de sapata, alavanca, colisão e o SapataCalc.
Capturas: /mnt/project-files/estructo/fatia-sapata/04-S1-ajustes.png e 05-S2-chanfrada-y-por-baixo.png.

## Pendências
- Ok visual do Eng. Rodrigo no PR #544.
