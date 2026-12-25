## 25/12/2026 — TK.4: armaduras como barras nativas no Tekla

**O que mudou**
- «Enviar ao Tekla» tem a opção «Enviar também as armaduras detalhadas» (D-3216).
- As barras dos detalhamentos vão em grupos nativos, presas às peças; o envio seguinte só refaz as que mudaram.

**Oráculo** (`tests/test_tekla_armaduras.py`): filas de estribos e barras postas à mão, e a contagem e o lugar das barras do edifício-exemplo.

**Conferido no Tekla 2025** (`tools/bench/tekla_armaduras.py`, modelo de teste): 5.377 barras em 754 grupos, contadas também à parte pela API.

**Pendências**
- As armaduras mudadas no Tekla não voltam ao Estructo.
- As estacas do edifício-exemplo não têm a geometria da armação no detalhe salvo.
