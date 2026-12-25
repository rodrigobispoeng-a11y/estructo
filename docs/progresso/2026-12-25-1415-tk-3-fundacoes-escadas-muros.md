## 25/12/2026 — TK.3: fundações, escadas e muros no envio ao Tekla

**O que mudou**
- «Enviar ao Tekla» leva sapata chanfrada, viga-alavanca, tubulão, escadas (lisa, plissada, com vigas inclinadas, em L e em U), muros e consolos, como
  peças nativas: placas com o perfil da peça, cortadas por planos. A viga-alavanca vai como viga, por dentro das sapatas.
- A sapata e o tubulão com fck próprio saem com o concreto deles.
- «Atualizar pelo Tekla» não cria aqui, como viga nova, a viga-alavanca que já existe.

**Oráculo** (`tests/test_tekla_formas.py`): volume das peças por varredura, contra as fórmulas das formas. No Tekla 2025 SP4 (`tools/bench/tekla_formas.py`),
volumes iguais aos do Estructo.

**Pendências**
- Plissada, balanço e em L foram conferidas só pelo teste das formas, não no Tekla; o consolo não tem teste próprio. A primeira rodada da escada em U somou peças antigas que ficaram no
  modelo depois de ela mudar de forma; repetida com o modelo sem elas, o volume bate. Sem a opção de apagar, essas sobras ficam no Tekla.
- Escada helicoidal e pilar inclinado continuam fora, e o relatório do envio diz.
- Na volta, as fundações ainda são só contadas (TK.3b).
