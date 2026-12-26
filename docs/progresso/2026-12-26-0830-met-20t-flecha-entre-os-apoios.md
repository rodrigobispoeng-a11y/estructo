## 26/12/2026 — MET.20t: flecha entre os apoios certos

- O vão se mede de um apoio certo ao seguinte, na barra inteira ou emendada. As peças soltas no caminho não o partem mais, e a barra por cima de outras vigas
  tem o balanço medido, também quando troca de função no beiral. Hipóteses e limites na D-3731.
- Testes em `tests/test_verificacao_metalica_met21.py`, contra a descida dos nós do pórtico. `tools/bench/flecha_pelos_nos.py` faz o mesmo em casos sorteados.
- Em 39 galpões das macros, 4.419 flechas: dez mudaram, todas abaixo de 0,06, e nenhuma passou a reprovar.
- Os balanços de uma marquise ligados por uma testeira, que passavam sem medida de balanço, também entraram (`seguros`).
- O braço inclinado contava como escora de si mesmo; agora nenhuma escora vale como apoio certo, e a ponta se mede pela descida real.
- Entra junto com o MET.20q, que sozinho aprovaria uma barra emendada por cima de vigas que a main reprova.
- A mesma medida vale para a terça com escora, os braços em quina e o console treliçado. Revisor independente: APROVADO, sem regressão.
