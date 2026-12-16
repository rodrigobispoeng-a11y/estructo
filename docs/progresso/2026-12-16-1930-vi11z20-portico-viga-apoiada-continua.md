## 16/12/2026 — VI.11z20: pórtico liga a ponta da viga apoiada em viga, como o TQS (D-2352)

- **Item:** VI.11 obra-padrão × TQS, esforços. Tipo V10 vão 1: Mk− na ponta sobre a V5 −0,61 (TQS) × 0 (rótula).
- **O que mudou:** critério `portico_viga_apoiada_continua` (padrão 1) em `portico.py`: a ponta apoiada em viga deixa
  de ter a rótula do giro (D-51/D-1930). Fixture `portico_viga_apoiada_rotula_antes_d2352` para os oráculos da
  rótula (D-1930); também no conjunto `padroes_antes_da_d2240`.
- **Teste:** `tests/test_portico_viga_apoiada_continua_d2352.py`; testes do pórtico, vigas e resultados TQS passam.
- **Pendências:** placar no PR.
