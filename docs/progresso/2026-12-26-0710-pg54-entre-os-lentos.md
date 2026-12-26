## 26/12/2026 — Teste do PG.54 entre os lentos

`tests/test_pilar_poligonal_memoria_pg54.py::test_mesmo_resultado_com_menos_metodo_geral` leva ~290 s num processo
só (medido na main de hoje, antes do #2489 e na de 20/12: o mesmo tempo, não é regressão). No lote, com o xdist sob
carga, passou dos 600 s do `faulthandler_timeout` e o worker caiu («worker 'gw2' crashed»), derrubando dois lotes
(#2542 com #2564 e #2445 com #2456). Vai para `TESTES_LENTOS` (`tests/conftest.py`): continua rodando na main
(lentos e seriais após a fila), só sai do lote e do pré-teste, como os outros de mais de ~20 s. Nada muda no teste.
