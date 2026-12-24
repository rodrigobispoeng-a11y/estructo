## 23/12/2026 — VI.11e5: vigotas justapostas da treliçada como o TQS (D-2632)

- **Rodadas no TQS V26.8:** EST-OP-LAJES-JUS2 (grelha linear e não linear) e a sonda EST-OP-LAJES-JUSS (24 vãos entre blocos e 12 larguras de borda).
- **O que mudou:** a vigota justaposta fissura; a laje com vãos maciços leva as cargas como o TQS (antes caía na regra antiga, pela largura
  tributária); quantas vigotas cabem no vão, T ou retângulo e a divisão das bordas seguem a sonda. A ida ao TQS leva os blocos da
  própria laje, com a largura do enchimento.
- **Medido com o aço do TQS:** flecha máxima das seis lajes entre −0,7 e −0,1 % (antes até −12,5 %).
- **Efeito nas obras:** nas treliçadas com justapostas mudam as cargas, os esforços e, com eles, o aço; vãos maciços de 20, 33, 34 e 46 cm passam a
  ter uma vigota a menos.
- **Testes:** `tests/test_grelha_nl_justapostas_d2632.py`, `tests/test_cargas_justapostas_d2632.py`, `tests/test_trelicada_justapostas_grelha_d1395.py`.
- **Roteiro:** `tools/bench/lajes_linha_a_linha_tqs.py`.
- **Pendências:** os dois casos sem regra da D-2632 (4 vigotas de 12 cm e borda de 11 cm).
