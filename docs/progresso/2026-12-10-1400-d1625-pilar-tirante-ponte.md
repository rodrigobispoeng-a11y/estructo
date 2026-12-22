## 10/12/2026 — D-1625: pilar tirante na importação e na ponte (normal perdida na OBRA-9)

- **Achado:** na reconstrução da OBRA-9 pela ponte (EST-OBRA9-R2), o P206 perdia a tração (−132,8 → −5,8 kN) e P208,
  P12 e P4 parte da normal. O P201 é «TIRANTE» no LDF da original (a V201 pendurada na V301); a importação não lia a
  palavra e a montagem só conhecia o rótulo «Tirante» da viga: o P201 ia ao TQS comprimido.
- **Mudou:** `importar_ldf` lê TIRANTE/COMPAT/TRACAO/ESCORA → `Pilar.trabalho` e NDETALHAR → `Pilar.detalhar`;
  `montar_no_tqs.COLUMNUSE_TQS` leva os 5 modos ao `columnModel` do TQS; a volta (`atualizar_original`) compara o modo
  inteiro.
- **Testes:** `tests/test_tqs_pilar_tirante_d1625.py` (12, oráculo à mão nas linhas da OBRA-9 sem nomes); os 75
  arquivos `tests/test_tqs_*.py` passam (774).
- **Rodadas no TQS V26 (notebook, segundo plano):** EST-D1620-MODOS mediu as palavras dos 5 modos (D-1625 fechada).
  EST-OBRA9-R3: o FXEXTME recusa tirante/escora sem P-Δ → a montagem liga o P-Δ quando há tirante ou escora (D-1626).
  EST-D1621-INE e R3B: inércia própria por trecho («INE»/«INF»/«CPT» do LDF) importada e levada ao
  `BeamInertia` do trecho (D-1622). R3D (critérios da original) não mexeu no P206; a causa era a viga de transição:
  o TQS V26 «pela geometria» enrijece só o vão do pilar nascendo, a original a viga inteira → a ida marca
  `transferGirder` nas vigas de transição do Estructo (D-1624).
- **Resultado (EST-OBRA9-R3F):** P206 −129,1 kN (original −132,8), P208 231,9 (232,8), P12 e P4 a < 1 % nos três
  lances; erro de N médio 3 % (mediana 1 %), antes 13 %; |M| médio 11 % (mediana 5 %), antes 25 %.
- **Fila:** carga linear da V201 junto ao pilar nascendo vira carga no pilar (3,9 tf); TRV (pé-direito duplo por
  planta) não vai pela ponte; duas vigas do Térreo marcadas como transição a mais; análise do Estructo sem o divisor
  de torção por trecho; volta sem comparar a inércia por trecho; critério de balanço mínimo do PARFOR (cada Save
  regrava o PARFOR).
