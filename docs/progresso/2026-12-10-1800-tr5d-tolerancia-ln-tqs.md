## 10/12/2026 — TR.5d: tolerância da LN das treliçadas = 5 %, como no TQS (D-1451 fechada)

- Valor lido no notebook com o leitor de critérios do próprio TQS V26 (NCRITEST.DLL, `CriteriosDeProjeto.Ler`,
  `LJT_PERCEMAXLNCIS`) sobre cópias dos .INL: 5 % no padrão do TQS e em todas as obras do escritório. No .INL: 1º campo
  da 2ª linha depois de «MASTRE3».
- Critério `lajes_trelicada_tolerancia_ln`: padrão 10 % (hipótese) → 5 %. Teste novo
  `tests/test_trelicada_tolerancia_ln_tr5d.py` (padrão e o limite de 5 % na seção de 16 cm, à mão).
- Censo nas obras com treliçadas: 83 verificações com V > VRd1 (9 com momento positivo), nenhuma muda.
- Pendências: nenhuma.
