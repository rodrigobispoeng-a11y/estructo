## 25/12/2026 — PRE.6j: vão da viga solidarizada até o pilar

- **Pedido:** da frente do edifício pré-moldado de referência (D-2835 e D-2974), pela regra 21: igual ao padrão do TQS.
- **Critério novo:** «viga solidarizada apoia no consolo», desligado de fábrica. A viga assenta no consolo só no peso próprio; nas cargas depois da solidarização, o vão vai até o eixo do pilar (D-2975).
- **Onde muda:** só na viga pré-moldada solidarizada sobre consolo de pilar. O momento positivo das cargas de depois sobe (28 % no caso de 8 m com consolos de 40 cm), e o momento de excentricidade delas no pilar some.
- **Onde não muda:** peso próprio, viga não solidarizada, apoio na aba e no topo, e concreto moldado no local, com o modelo analítico igual barra por barra.
- **Testes:** `tests/test_solidarizada_ate_o_pilar_pre6j.py`, com contas à mão no pórtico e na grelha, nos Modelos IV e VI, nos diagramas, no consolo, na armadura da peça e no pilar-parede em faixas. Os da PRE.6b que supunham a viga solidarizada
  no consolo ligam o critério, com as mesmas contas.
- **Concreto armado e protendido:** nenhum padrão de detalhamento mudou.
- **Dependências:** nenhuma nova.
- **Pendências:** conferir no EST-PRE-01 se o TQS leva o vão até o eixo ou até a face do pilar.
