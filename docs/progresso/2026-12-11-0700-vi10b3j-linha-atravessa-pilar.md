## 11/12/2026 — VI.10b3j: linha de laje que atravessa o pilar com viga vai ao centroide (D-1931)

- Achado da VI.10b3i: a VPROT101 da OBRA-2 recebia ~800 kN contra ~600 kN do TQS; no FOR0001.POR o TQS põe 11,5 tf
  para cima a ±0,35 m do P29.
- Causa: no .GRE do TQS a linha de laje maciça que atravessa o pilar vai por barras rígidas a um nó no centroide com Z
  preso, também no pilar com viga (P29 da OBRA-2, P7 da obra Raquel); a viga que passa a 18 cm pendura na laje. O
  Estructo dava G11 por face (Z elástico, divisor 4). Na treliçada (P7 da obra Welington) o TQS mantém o G11 por face.
- `analitico/grelha.py`: `linha_atravessa_pilar` (só maciça ou capitel, vínculo «Conforme critérios», corda sem faixa de
  viga, laje além da face oposta); critério `grelha_linha_atravessa_pilar_no_centroide` (padrão 1).
- Teste `tests/test_grelha_linha_atravessa_pilar_d1931.py` (oráculos à mão); os testes que medem o G11 por face (D-186)
  ganham o critério novo desligado na montagem, sem mudar oráculo. Testes de grelha, G11, transferência e pórtico passam.
- OBRA-2 (nuvem): barra 568 da VPROT101 +19,7 → +65,1 kN (TQS +65,8); reação no P29 289 → 185 kN (TQS 172); placar
  803 → 798 fora (reações de vigas 251 → 255 dentro, pilares 298 → 299), nada piora.
- Pendência: momentos da VPROT101 no P29 ainda −270/−290 × TQS −316/−332 kN·m (rigidez e torção da protendida); o
  comparador não casa VPROT101 × V801.
