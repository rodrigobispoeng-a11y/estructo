## 23/12/2026 — VI.11e3r1: apoio de nervurada unidirecional com bidirecional como o TQS

Modelo-padrão novo (`--uni-bi`, EST-OP-LAJES-UNB) com sete apoios entre os dois tipos, em duas cargas, rodado no TQS V26.8 do notebook.

- Negativo do apoio: cada laje com a seção, o momento e a mínima dela, e vale a maior (D-2730). Antes valia a seção da primeira laje pelo nome.
- Aço dos apoios a até 1 % do FAN; momentos das nervuras a até 0,5 %.

- Placar do modelo: esforços e reações todos na meta de 2 %; aço das vigas 263 de 264. A que faltava (V5 do Piso 2) era a leitura da zona de
  negativos na corda do diagrama, corrigida pela parábola (D-2731).

Testes: `test_laje_negativo_uni_com_bi_d2730.py`, `test_obra_padrao_lajes_uni_bi.py` e `test_vigas_zona_negativa_parabola_d2731.py`.

A faixa da bidirecional junto da viga nesses apoios vem da VI.11e3r (D-2643).
