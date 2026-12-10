## 10/12/2026 — VI.4: aviso C-12 do pilar que nasce em laje fora do modelo VI (ADR-0016)

- `estructo/modelo/consistencia_planta.py`: C-12 (aviso, não bloqueia) no pavimento onde o pilar nasce em laje quando o
  edifício não está no modelo VI: o TQS exige o VI nesse caso; no IV fica a aproximação da IP.2 (D-1377).
- `estructo/modelo/elementos.py`: C-12 vai à Central de avisos, no grupo dos pilares.
- Teste `tests/test_aviso_modelo_iv_vi4.py`.
