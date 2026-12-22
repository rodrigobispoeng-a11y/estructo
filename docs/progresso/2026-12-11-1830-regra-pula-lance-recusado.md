## 11/12/2026 — D-2063: regra do lance de cima pula o lance recusado

- `uniformizacao.CriterioLances.atravessa_recusado`; critério `pilares_regra_atravessa_recusado` (padrão sim).
- Testes à mão em `tests/test_pilar_uniformizacao.py` (lance com erro e lance impossível pela própria regra).
- Pendência: rodar a OBRA-7 depois do lote (#1430, #1431 e este) e comparar com o As necessário do LISPIL.
- D-2064: critério `pilares_aco_crescente_prumada` (padrão não), `CriterioLances.crescente`; testes à mão.
