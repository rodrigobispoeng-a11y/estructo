## 12/12/2026 — PG.49 Barra do método geral inteira no núcleo (G1c)

Item G1 do 2º diagnóstico, parte da barra (ordem do Rodrigo 12/12 21h43: G1 → G3 → G2). Depois do PG.48 o perfil de
P9/P13/P21 da OBRA-3 mostrava 66 % do tempo em `analisar_barra_obliqua`, e um terço disso na cola em Python do
`_BarraObliqua` (vetores, jacobiano, `np.linalg`) e no 1º Newton de cada barra, que roda sem planos e cai no
`equilibrio` em Python em todos os nós e todas as iterações.

Agora `analisar_barra_obliqua` monta a barra e entrega tudo ao núcleo (`BarraNucleo.analisar`): estado, resíduo,
jacobiano bloco a bloco, Newton com busca linear e a continuação com o sinal do determinante. `a @ z`, `b @ φ`,
`solve`, `det` e a norma chamam os laços do próprio numpy (gufuncs `matmul`, `solve1`, `det` e o `cblas_ddot` da
OpenBLAS dele), conferidos contra o numpy na ponte (`nucleo.lacos_barra`). A curvatura sem plano inicial também foi
para o núcleo (`LeiNucleo.curvatura_fria`: o Newton do `equilibrio` a partir de (1e-4, 0, 0), com o resíduo e a
tangente desse plano uniforme calculados pelo Python uma vez por lei). Nó que o núcleo não cobre (plano uniforme,
continuação em carga, região de confiança): o núcleo chama a própria `lei.curvatura` em Python e guarda a resposta
na memória da lei. Sistema singular ou caso estranho: a barra inteira volta para o Python.

Medida (nuvem 4 CPUs, OBRA-3 R02, P9/P13/P21, 1 processo, sem perfilador): 117,3 → 83,2 s (−29 %), sha ec3324600bf3
igual ao do PG.48. Perfil depois: barra no núcleo 54 % (quase tudo a integração da seção), ELU da seção 28 % (próxima
fatia). Teste: `tests/test_barra_rust_g1c.py` (21 barras em 3 seções, uma assimétrica, com recusas; curvatura sem
plano inicial; laços do numpy).
