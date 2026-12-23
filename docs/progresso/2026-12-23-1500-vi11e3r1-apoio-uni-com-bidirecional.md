## 23/12/2026 — VI.11e3r1: apoio de nervurada unidirecional com bidirecional como o TQS

Modelo-padrão novo (`--uni-bi`, EST-OP-LAJES-UNB) com sete apoios entre os dois tipos, em duas cargas, rodado no TQS V26.8 do notebook.

- Negativo do apoio: cada laje com a seção, o momento e a mínima dela, e vale a maior (D-2730). Antes valia a seção da primeira laje pelo nome.
- Aço dos apoios a até 1 % do FAN; momentos das nervuras a até 0,5 %.

Testes: `test_laje_negativo_uni_com_bi_d2730.py` e `test_obra_padrao_lajes_uni_bi.py`.

Pendência: a faixa da bidirecional junto da viga (VI.11e3r), abaixo do TQS também nesses apoios.
