## 06/12/2026 — IU.F23: calculadoras de laje e de estaca calculam fora da linha da interface

Rodada com a vigia de travamentos (pedido do Eng. Rodrigo, 06/12): ao abrir, e a cada «Calcular», a calculadora de laje
travava a tela ~3,4 s (solução da grelha 1,7 s + plantas 1,7 s) e a de estaca ~1,8 s (capacidade, armadura mínima do
FundaCalc e detalhe), tudo na linha da interface.

- A parte de domínio (sem Qt) do «Calcular» passou para `em_segundo_plano.executar`, com a janela de andamento
  («Calculadora de laje», «Calculadora de estaca»); a tela se monta depois, com o mesmo resultado (as mesmas funções,
  na mesma ordem: bit a bit igual).
- Vigia na nuvem (edifício-modelo aberto): laje 1,9 s → 0,5 s; estaca 1,3 s → 0,8 s de tela parada (o resto é a
  montagem das tabelas e da vista do detalhe).
- Sem mudança de desenho nem de cálculo. Testes das calculadoras (82) passando.
