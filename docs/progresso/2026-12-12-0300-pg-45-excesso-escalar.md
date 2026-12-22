## 12/12/2026 — PG.45 Limites de deformação dos pilares em escalares

Depois do PG.44, `momento_curvatura._excesso` ainda pesava ~9 % dos pilares (o `np.vstack` dos contornos e as contas em
vetor de 4 vértices a cada ponto da curva). Agora os vértices ficam guardados na seção e as contas são em floats, as
mesmas do numpy elemento a elemento, na mesma ordem; o tipo devolvido é o de antes (numpy.float64 quando o termo do
pivô C vence).

Medida (nuvem, OBRA-3 P9/P13/P21, dois processos lado a lado): 114,7 → 106,0 s, sha 4b82a56fc783 igual. Teste:
`tests/test_excesso_rapido_pg43.py` agora confere também o tipo e uma seção circular (oráculo = a conta original).
