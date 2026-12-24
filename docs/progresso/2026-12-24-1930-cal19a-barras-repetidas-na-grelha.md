## 24/12/2026 — CAL.19a: barras repetidas na grelha guardam os seus esforços (D-2706, V130 da OBRA-2)

- Sintoma: o detalhe da V130 (14/35, 13,8 m) da OBRA-2 não saía, «impossível dimensionar», com 1 269 kN·m.
- Causa: a grelha da Cobertura ficava fora do pórtico, por barras de laje com o mesmo id. A V130, que se apoia nas lajes, virava um balanço.
- A origem (blocos da treliçada desalinhados por micrômetros) é corrigida na D-2334, no item VI.11f1. Aqui entra a proteção para qualquer
  outra origem: a barra repetida entre os mesmos dois nós ganha id próprio.
- Medido na OBRA-2 só com esta proteção, e também junto com a D-2334: Md da V130 de 1 268,9 para 28,5 kN·m (TQS: cerca de 21 característicos).
- Teste: `tests/test_grelha_barras_repetidas_d2706.py` (equilíbrio dos nós de laje).
- Pendente: a V142 da OBRA-2 segue sem detalhe («A viga não tem apoio.»), como antes.
