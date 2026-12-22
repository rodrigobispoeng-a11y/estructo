## 12/12/2026 — D-2078 força horizontal às vigas de travamento quando a treliça não fecha (OBRA-7, BE49/BE59)

- `calculo._trelica`: terceira tentativa sem Vx, Vy no pilar (às vigas de travamento no topo, D-210) quando a treliça
  segue sem solução e há força horizontal não absorvida. BE49 e BE59 fecham nas 140 combinações.
- Teste: `test_blocos_horizontal_travamento_d2078.py` (estática: estacas sem força horizontal, ΣR = N).
