## 10/12/2026 — D-1702: ELU da protendida com armadura dupla (OBRA-9 R02, VPROT201/204)

- `protensao_calculo._elu_dupla`: com x > x_lim, x = x_lim e As′ × As no binário (14.6.4.3, 17.2.4.1), igual às vigas
  comuns; `_completar_elu` soma a As′ à face comprimida e avisa o valor.
- OBRA-9 R02: VPROT201 11 → 8 cordoalhas (antes o ato estourava a compressão e o ELU falhava); VPROT204 8 passa no ELU.
- Teste `tests/test_protendida_armadura_dupla_d1702.py` com oráculo à mão (20 × 50, Md 300 kN·m: As′ 4,729, As 15,772 cm²).
- Pendente: regra de escolha do número de cordoalhas (estimativa β × menor que passa), em cartão.
