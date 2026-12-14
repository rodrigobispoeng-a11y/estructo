## 14/12/2026 — IU.F96: apoios e marcas só das vigas refeitas

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: «trabalhe nesses cortes de tempos até atingirmos as
metas de desempenho avançada»).

Achado (perfil do mover pilar na OBRA-7, TÉRREO): o M3 refaz as vigas perto do que mudou rodando a conta com elas e mais
duas voltas de vizinhas (`refeitas_de`). `_vigas_da_planta` calculava os apoios (`apoios_da_viga`), as marcas
(`marcas_de_apoio`) e as pontas nas faces dos pilares (`ponta_na_face`) de todas as vigas da roda, e só as das refeitas
eram usadas.

O que mudou: `_vigas_da_planta(..., alvos)` devolve só as figuras das vigas de `alvos`, com apoios e marcas calculados
só para elas. Os apoios e as marcas de uma viga leem os contornos e os eixos das outras (não os apoios delas), que
continuam calculados para toda a roda: o resultado é o mesmo.

Igualdade: 124 comandos em OBRA-7, OBRA-2 e OBRA-3 com `ESTRUCTO_CONFERIR_PLANTA=1` (cada redesenho por partes
conferido com a conta inteira) e o retrato do MS.2: 0 diferenças. Testes da planta, do M3 e das vigas passam (o espião
de `tests/test_planta_por_partes_m3.py` passou a repassar o argumento novo).

Medida (OBRA-7, `figuras_da_planta` depois de mover um pilar, 20 de cada, alternado no mesmo processo, P50): TÉRREO
38,0 → 29,2 ms; LAZER 40,4 → 33,2 ms.
