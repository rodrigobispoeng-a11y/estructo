## 12/12/2026 — PG.46 Newton do equilíbrio dos pilares no núcleo compilado

Depois do PG.44/45, o laço do Newton (`equilibrio._newton`) ainda gastava em Python e no despacho do numpy (`np.array`,
`np.linalg.solve` de 3×3, `x + passo·dx`, a norma) quase o dobro do que a seção compilada gasta. O laço inteiro passou
para o núcleo (`SecaoNucleo.newton`), na mesma ordem de contas, chamando as mesmas rotinas que o numpy chama: o laço do
gufunc `solve1` (LAPACK dgesv da OpenBLAS do numpy) e o `cblas_ddot` dessa OpenBLAS. A ponte (`nucleo.lacos_linalg`)
confere as duas contra o numpy antes do uso; se o núcleo parar (plano uniforme na busca, sistema singular), o laço em
Python refaz a partir do mesmo plano.

Medida (nuvem, OBRA-3 P9/P13/P21, dois processos lado a lado): 121,0 → 95,1 s (−21 %), sha 4b82a56fc783 igual.
Teste: `tests/test_newton_rust_pg46.py` (Newton e `equilibrio` completo, com e sem o núcleo, 3 seções, bit a bit).
