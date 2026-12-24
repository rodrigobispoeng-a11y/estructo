## 23/12/2026 — VI.11d2s9: aço dos pilares retangulares como o TQS (D-2626)

- **Causa do P1 e do P5 do lance 2 (TRANS-16):** o TQS divide a seção em quadros (20 por lado, pelo ajuste) e aplica o encurtamento limite do concreto
  no centro do quadro extremo; o Estructo aplicava na face. Era também a diferença de 2 % da D-2608.
- **O que mudou:** critério `pilares_secao_malha_tqs` (sim), com Es = 2100 tf/cm² do critério do TQS. A memória de cálculo traz a hipótese.
- **Conta da seção isolada:** 465 arranjos da LISPIL de quatro edifícios, com os esforços do TQS: de −1,7 a +5,0 % para −1,6 a +0,6 %.
- **TRANS-16 processado na nuvem:** aço dos pilares 305 de 305 lances na meta, nenhum a mais de 5 % (257 até 1 %). P1 18,94 × 18,70 cm² e
  P5 18,09 × 17,50 cm² (antes 19,36 e 18,50; corrigido em 23/12: a entrada dizia 18,75 e 17,90, que não saem do processamento). Vigas 586 de 586; V8 da Transição 5,92 × 5,93 cm² (já pela D-2624).
- **Contra a segurança frente à 17.2.2** (até ~4 % menos aço): na lista «rever pela norma».
- Testes: `tests/test_pilares_secao_malha_d2626.py`, com a conta à mão. Roteiro novo: `tools/bench/as_pilares_lispil.py`.
- Revisão independente: conta aprovada; pediu a hipótese na memória, o Es das outras formas na D-2626 e testes a mais (feitos).
- Pendente: placar inteiro do TRANS-16 no notebook (com a folga de três casas); pilares esbeltos (λ > 90) com o Es do TQS.
