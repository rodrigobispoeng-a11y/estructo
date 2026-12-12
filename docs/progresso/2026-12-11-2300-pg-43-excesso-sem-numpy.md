## 11/12/2026 — PG.43 Limites de deformação dos pilares sem o numpy por barra

Com a seção no núcleo Rust (PG.R2/R3), o maior resto próprio dos pilares era `PlanoDeformacao.em` chamado barra a barra
em `momento_curvatura._excesso` (~6 % da OBRA-3 P9/P13/P21 com o núcleo). A deformação de cada barra passa a ser
e0 + φx·y + φy·x em floats, a mesma conta, na mesma ordem, do numpy em 0-d.

Medida (nuvem, Python puro, OBRA-3 P9): 932,4 → 893,9 s, sha 4f5d00888038 igual. Teste
`tests/test_excesso_rapido_pg43.py` (oráculo = a conta antiga).
