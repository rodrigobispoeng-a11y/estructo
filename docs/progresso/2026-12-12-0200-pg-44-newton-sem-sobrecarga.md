## 12/12/2026 — PG.44 Newton do equilíbrio sem a sobrecarga do Python

Com a seção e o ELU no núcleo Rust (PG.R2/R3), o que sobrava em volta do Newton de `equilibrio._newton` era Python
puro: montar `PlanoDeformacao` e `Esforcos`, a chave da `_geometria` a cada avaliação e o despacho do
`np.linalg.norm`. Agora o resíduo sai direto do `SecaoNucleo.esforcos` (plano uniforme ou sem núcleo: a conta de
antes) e a norma é sqrt(x·x), que é exatamente o que o `np.linalg.norm` faz num vetor real.

Medida (nuvem, 1 processo, OBRA-3 P9/P13/P21, main de 12/12 com PG.38 e PG.43): 124,6 → 113,6 s, sha 4b82a56fc783
igual. Teste `tests/test_newton_rapido_pg44.py` (oráculo = o Newton antigo copiado no teste, bit a bit, 300 casos).
Desde o começo do dia, no mesmo trecho: 1.138 s (Python) → 113,6 s.
