## 28/11/2026 — L.6d: flecha diferida das lajes com ρ′ da armadura real e a idade t0

`estructo/lajes/flecha_diferida.py`: `alfa_f`, `rho_linha_no_no` (ρ′ no nó pela armadura real das barras da grelha) e
`flecha_total` (17.3.2.1.2). Critério novo `flecha_idade_t0` (Vigas e Lajes, padrão 0 = Δξ = 2; contagem 252, Vigas
43); as flechas das vigas leem o critério. Hipóteses na D-822. Testes à mão em `tests/test_flechas_grelha_nl.py`
(ξ da Tabela 17.1, ρ′ do negativo de borda). Pendência: a thread TQS × Estructo troca o αf = 2 fixo das lajes em
`flechas_grelha.flechas_das_lajes` por `flecha_diferida.alfa_f(rho_linha_no_no(...), t0)`.
