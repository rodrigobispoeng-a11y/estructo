## 15/12/2026 — IU.F100: faces ocultas só das vigas refeitas

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Na conta das vigas perto do que mudou (M3), `_figuras_vigas` calculava as faces vistas e ocultas (`_faces_rentes_a_laje`)
de todas as vigas da roda, e as figuras das vizinhas eram descartadas depois. Agora recebe os `alvos`: as faces saem
só para as refeitas e, para a oculta de uma refeita, as vistas das vizinhas cuja caixa encosta na dela (a vista que
cobre a oculta é colinear a menos de 5e-4 m, `_fora_das_linhas`). A conta inteira (sem `alvos`) não muda.

Conferência: com `ESTRUCTO_CONFERIR_PLANTA=1`, testes do M3, MS.2, M2b, IU.F98, das faces ocultas e 243 comandos em 3
obras reais iguais à planta inteira.

Medida (OBRA-7 LAZER, 39 pilares movidos, coleta de lixo desligada como no programa): figuras da planta P50 28,3 →
25,9 ms.

Lição: as medidas em Python puro (sem a QApplication) também precisam desligar a coleta de lixo automática (o programa a
controla): sem isso, `_lado_comum` parecia levar 16 ms por comando (é 1 ms).
