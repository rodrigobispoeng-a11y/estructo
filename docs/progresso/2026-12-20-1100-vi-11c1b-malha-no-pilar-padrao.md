## 20/12/2026 — VI.11c1b: malha da laje dentro do pilar ligada por padrão (D-2367, decisão do Eng. Rodrigo)

- Cartão de 20/12: «Ligar por padrão». `grelha_malha_dentro_do_pilar` (D-2125) e `grelha_laje_cruza_viga_no_pilar`
  (D-2124) com padrão 1, como o TQS V25 (modelo de geometria especial) e V26 (OBRA-8).
- Medido: edifício-exemplo com a mesma assinatura do global (`tools/bench/global_assinatura.py`: vigas e documentos
  iguais); obra-padrão principal com o mesmo placar (536/536, 1596/1596, 268/268). Muda só onde a linha da laje
  atravessa o pilar (lajes lisas e nervuradas apoiadas direto no pilar).
- Testes: padrões no catálogo (D-2124, D-2125); os oráculos da regra anterior (D-2121, K.3d5c, D-2031) usam a fixture
  `malha_no_pilar_antes_d2367`, sem mudar oráculo. Testes de grelha: 667 passaram antes do ajuste das 3 fixações.
