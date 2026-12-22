## 12/12/2026 — D-2076 pressão de contato com Ac1 homotética em todo pilar (OBRA-7)

- `complementares.contato`: sai a regra «retângulo com lados em proporção > 2 sem aumento» (D-241, item 4).
  `test_blocos_complementares.py`: os dois casos 0,2 × 0,6 passam a fator 3,3 (k 4,17 e 4,04, limitado), à mão.
- `nos._lados_pilar` (D-2074): pilar não retangular pelo quadrado de mesma área; retângulo girado pelos lados próprios.
