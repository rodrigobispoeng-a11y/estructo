## 15/12/2026 — IU.F102: snap depois do comando sem refazer a soma das referências

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Achado (perfil do lançar pilar, OBRA-7 TÉRREO): depois de cada comando, o primeiro movimento ou clique refaz as
referências do snap (as da planta mudaram). `_referencias_com_linhas` somava a elas as dos eixos e as dos desenhos com
`snaps.somar`, que chamava `snaps.referencias` com as listas das duas: as ~4 mil referências da planta passavam de
novo por `_sem_repetidos` e pela conversão a float, duas vezes.

O que mudou: as duas parcelas já saíram de `referencias` (pontos sem repetidos, coordenadas em float, polígonos com 3
ou mais vértices); `somar` só junta as tuplas e tira os repetidos entre elas (o primeiro de cada ponto fica, como
antes). Teste novo `tests/test_somar_referencias_iu_f102.py`: 200 pares sorteados, com pontos repetidos e quase
repetidos, comparados com a conta de antes.

Medida (OBRA-7 TÉRREO, lançar pilar com o clique e o snap, alternado no mesmo container): P50 128 → 119 ms.
Os testes que tocam snaps e referências (210 arquivos) passam.
