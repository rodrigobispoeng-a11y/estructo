## 12/12/2026 — VI.10pt1: parede sobre a treliçada na barra mais próxima, como o TQS (D-2100)

- `analitico/cargas.py`: na laje treliçada, a carga linear (parede) fora das vigas vai pedaço a pedaço à barra mais
  próxima, no trecho projetado (`_partes_na_mais_proxima`), sem espalhar num raio (D-111). Critério novo
  `grelha_parede_trelicada_mais_proxima` (Análise › Lajes, padrão 1).
- Teste com oráculo à mão: `tests/test_parede_trelicada_d2100.py` (paralela toda na vigota mais próxima, perpendicular
  pelas bissetrizes entre as linhas, resultante e momento exatos, critério desligado volta a espalhar, só treliçada).
- Medida em 8 obras reais (199 vigotas sob parede, contra o Md da grelha do TQS): erro do Md 20 → 13 %; vigotas com As
  abaixo de 90 % do TQS 81 → 39; Σ As 90 → 99 % do TQS. Pilares: neutro (a resultante não muda).
- Pendência: rigidez das nervuras transversais junto dos pilares (OBRA-9 L206), na D-2100.
