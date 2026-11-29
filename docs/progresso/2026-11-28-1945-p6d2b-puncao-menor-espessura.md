## 28/11/2026 — P.6d2b: punção com duas lajes no pilar usa a menor espessura

- O que mudou: `estructo/puncao/do_modelo.py::laje_do_pilar` deixa de pegar a primeira laje maciça pelo nome e escolhe
  a de menor espessura entre as que tocam o pilar (menor d, τSd maior; hipótese conservadora da revisão da D-490).
- Teste: `test_duas_lajes_no_pilar_usa_a_menor_espessura` (oráculo à mão: L1 h = 20 cm e L2 h = 16 cm dividindo o
  pilar; esperado L2 nas duas ordens). Testes de punção do modelo e do desenho: 21 passaram.
- Pendências: d e ρ pelo negativo dimensionado (segundo ponto da D-490), P.6d3, pilar com viga numa direção, L/U/T e
  girados, colapso com a positiva, memorial de punção.
