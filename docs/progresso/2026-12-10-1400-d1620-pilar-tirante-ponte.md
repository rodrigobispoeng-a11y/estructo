## 10/12/2026 — D-1620: pilar tirante na importação e na ponte (normal perdida na OBRA-9)

- **Achado:** na reconstrução da OBRA-9 pela ponte (EST-OBRA9-R2), o P206 perdia a tração (−132,8 → −5,8 kN) e P208,
  P12 e P4 parte da normal. O P201 é «TIRANTE» no LDF da original (a V201 pendurada na V301); a importação não lia a
  palavra e a montagem só conhecia o rótulo «Tirante» da viga: o P201 ia ao TQS comprimido.
- **Mudou:** `importar_ldf` lê TIRANTE/COMPAT/TRACAO/ESCORA → `Pilar.trabalho` e NDETALHAR → `Pilar.detalhar`;
  `montar_no_tqs.COLUMNUSE_TQS` leva os 5 modos ao `columnModel` do TQS; a volta (`atualizar_original`) compara o modo
  inteiro.
- **Testes:** `tests/test_tqs_pilar_tirante_d1620.py` (12, oráculo à mão nas linhas da OBRA-9 sem nomes); os 75
  arquivos `tests/test_tqs_*.py` passam (774).
- **Pendente:** rodada EST-OBRA9-R3 (normais × original) e EST-D1620-MODOS (palavras TRACAO/ESCORA, hipótese D-1620).
