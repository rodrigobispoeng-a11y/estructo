## 11/12/2026 — IU.F29: vizinhos do recorte 3D em vetor

- `encontros._vizinhos`: as caixas dos prismas perto da união dos alterados vão para um vetor numpy e as seis
  comparações do laço (caixas em planta com folga de 1 mm e faixa de cotas com `TOL_Z`) saem em lote de 4096; mesmo
  conjunto. `_caixa_guardada` guarda a caixa no próprio prisma (imutável), sem refazer o hash do contorno.
- OBRA-7 (xvfb): mover viga 6,08 → 5,58 s, desfazer mover 3,27 → 2,66 s. O resto do mover é conferência do projeto
  (PRs #1339/#1342 da thread «Tornar os comandos do editor instantâneos») e a cópia de recuperação.
- Teste: `tests/test_mover_obra_grande_iuf29.py` (laço antigo como oráculo, 40 rodadas com caixas encostadas).
