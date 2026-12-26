## 12/12/2026 — VI.10pt3: linha da treliçada atravessa o pilar também no sentido decrescente, como o TQS (D-2102)

- `analitico/grelha.py`: `vigota_alem_do_pilar` deixa a linha sair do pilar no sentido decrescente da coordenada
  (`_atravessa_decrescente`). Critério novo `grelha_vigota_atravessa_pilar_decrescente` (Análise › Lajes › Pilares,
  padrão 1).
- Teste com oráculo à mão: `tests/test_vigota_atravessa_pilar_decrescente_d2102.py`.
- Medida: nas 9 obras com treliçada a regra dispara no P19 da OBRA-3 R00 e no P11 da OBRA-13, como o .GRE do TQS, e
  no P22 da OBRA-10. 13 vigotas mudam; erro médio do Md × TQS 22 → 9 % (L309 da OBRA-3 inteira dentro de 3 %).
- Pendência: a vigota x = 18,527 da L102 da OBRA-10, que o TQS não lança (arranjo das vigotas); a vigota y = 9,183 da
  OBRA-13 ainda abaixo do TQS (5,1 × 7,0 kN·m).
