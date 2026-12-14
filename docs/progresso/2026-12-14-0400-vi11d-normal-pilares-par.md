## 14/12/2026 — VI.11d normal dos pilares pelo pórtico par do TQS (D-2237)

- `tqs/comparar_pilares.normais_verticais(portico, vtn=False)`: caso 1 do TQS ↔ pórtico enrijecido; casos «- VTN» do
  RSX ↔ VTN do Estructo (`portico_rsx.lances_xy`); sem transição, o elástico.
- Obra-padrão, placar 5b: esforços verticais dos pilares 381 → 431 de 508, pórtico (VTN) 378 → 415 de 500.
- Teste: `tests/test_comparar_pilares_portico_par_d2237.py`.
