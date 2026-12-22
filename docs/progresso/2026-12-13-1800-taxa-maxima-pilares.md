## 13/12/2026 — D-2065: taxa máxima dos pilares como critério

- `verificacao.verificar_arranjo(taxa_maxima=0.08)`, repassada pelas buscas retangular e poligonal, pela calculadora
  e pela memória; `OpcoesPilar.taxa_maxima` e critério `pilares_taxa_maxima` (padrão 8 %). Resultado igual com o padrão
  (a chave dos arranjos guardados só muda fora do padrão).
- Testes: `tests/test_pilar_taxa_maxima_d2065.py` (10 φ 25 em 20 × 50 à mão).
