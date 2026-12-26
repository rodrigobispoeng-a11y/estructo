## 10/12/2026 — BR.4: o rebaixo da base da estaca broca volta ao TQS como «DFS»

- `tqs/ida._pilar`: a broca leva «broca»: true e «dfs» (cm) = `rebaixo_base` quando há rebaixo (D-1406).
- `tools/tqs_ponte/montar_no_tqs.py`: operação `pilar_base` grava o `ColumnDetailing.baseRecess` no pilar criado
  (`Montador._pilar_base`).
- `tqs/atualizar_original`: campo «dfs» do pilar na volta (rebaixo da base).
- Testes: `tests/test_broca_ida_tqs.py` (ida com DFS 100 da OBRA-3 em miniatura, plano, montador e volta).
- Pendente: conferir numa rodada no TQS que o DFS gravado sai no LDF da planta em que a broca nasce.
- D-1405 DECIDIDA pelo Eng. Rodrigo em 10/12/2026 03h01 UTC (cartão): broca com menos de 2 m é aceita com aviso (BR-03).
