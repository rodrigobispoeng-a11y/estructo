## 21/12/2026 — IU.F161: o recorte da edição no 3D olha só a vizinhança de cota

Frente do modelador (continuação do IU.F160). Com o pilar vizinho fora do recorte, o apagar viga do LAZER da OBRA-7
recortava 38 prismas, mas `_recortar_encontros` ainda percorria os ~24 mil prismas do edifício (21,7 mil cubetas):
`fechar_cantos` de todas as vigas (~6 ms), os cortadores dos cortes em 3D (~4 ms) e as listas e caixas do edifício
inteiro. Recorte sem tela 20 ms na nuvem; no notebook 47–156 ms de CPU na linha de fundo.

**O que mudou:** com `somente` (a edição), `encontros._vizinhanca_da_edicao` deixa só os prismas que podem mexer nos
alvos, na ordem de entrada: os alvos; pilares, lajes, sapatas e blocos cuja faixa de cota toca a de algum alvo (folga
`TOL_Z`); e as vigas dos grupos (pavimento, ocorrência) cuja faixa toca, com o grupo inteiro. Por que dá o mesmo:
`ganha`, `ganha_em_parte`, `_aparar_estacas` e `_recortar_em_3d` só agem entre faixas de cota que se tocam; só esses
tipos recortam, aparam ou cortam em 3D; `fechar_cantos` estica e corta vigas só dentro do grupo e não muda cotas; as
emendas só olham os prismas do próprio elemento. O edifício inteiro (abrir, `somente` None) segue como estava.

**Provas:** `tests/test_recorte_vizinhanca_iu_f161.py` (a vizinhança conferida à mão num edifício de dois pisos com
fundação; o recorte de cada elemento e de cada par igual ao recorte com o edifício inteiro; o canto em L fecha com o
grupo). `tools/bench/recorte_vizinhanca_igual.py 7 40`: 11 obras (OBRA-1, OBRA-2, OBRA-3, OBRA-7, o exemplo e mais seis
da emissão), ~1.450 recortes, 0 diferenças prisma a prisma. Testes do 3D, da cena, dos encontros e do IFC passam.

**Medida (nuvem, `recorte_apagar_viga.py`, A = main × B, A/B/A/B, n=10):** recorte 23,2/26,8 → 9,1/6,3 ms. Na prova,
tempo somado do recorte da OBRA-7 5,4 → 3,4 s (o mover pilar pega a altura toda e ganha menos).

**Pendência:** medida no notebook (F160 e F161 juntos).
