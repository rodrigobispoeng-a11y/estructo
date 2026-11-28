## 28/11/2026 — U.15b αb, λ1, M1d,mín e M2 no memorial do pilar (M.8b)

O que mudou:
- `pilares/secoes_lance.py`: `DirecaoLance` guarda a análise de esbeltez da direção (`esbeltez`, `nd`, `h`) e
  `SecaoLance` guarda as duas direções (`direcoes`) nas seções intermediária e de máximo de 1ª ordem. Os campos ficam
  fora da comparação e do hash: os números do motor não mudam.
- `pilares/memoria_pilar.py`: a seção «esbeltez e 2ª ordem local» escreve, para cada direção da combinação que governa
  a intermediária, M1d no topo e na base, M1d,mín (11.3.3.4.3), αb com o caso da 15.8.2, e1/h, λ1 com os limites 35 e
  90, λ × λ1 (dispensada ou calculada), M1d,A, Md,tot (15.8.3.3) e M2 = Md,tot − M1d,A, em tf·m. No método geral e
  em resultados sem o registro, a seção fica como antes (só o λ).
- `tests/test_memorial_m8_segunda_ordem.py` (3): oráculo à mão do caso A (20 × 50 cm, C30, Nd = 1200 kN): direção y
  com 2ª ordem (M1d,mín = 2,57 tf·m, λ1 = 35,0, λ = 52,0, Md,tot = 5,17 tf·m, M2 = 2,60 tf·m) e direção x dispensada
  (λ = 20,8 < 35,0, Md = 3,67 tf·m).

Pendências: figuras (seção do pilar, diagramas da viga) e anexo de auditoria (U.15r); U.15m; U.15p.
