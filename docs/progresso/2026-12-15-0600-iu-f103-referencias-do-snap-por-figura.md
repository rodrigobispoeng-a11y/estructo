## 15/12/2026 — IU.F103: referências do snap guardadas por figura

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Achado (tempo de parede por fase no programa, OBRA-7 TÉRREO, lançar pilar): depois de cada comando, o primeiro
movimento ou clique refaz as referências do snap. `planta.referencias_de_snap` passava pelas ~3.400 figuras (com as
cubetas), convertia todos os pontos e segmentos a float e tirava os repetidos: 24 ms. A soma com as linhas e os
desenhos (`snaps.somar`, IU.F102) refazia as chaves dos ~14 mil pontos: 10 ms.

O que mudou:
- a parte de cada figura (pontos com a chave de `_sem_repetidos`, segmentos, eixos, polígonos e inserções em float) fica
  guardada pela figura (a figura que não mudou é a mesma do redesenho anterior); a soma tira os repetidos na ordem,
  como `snaps.referencias`;
- `Referencias` leva as chaves dos pontos (`_chaves`, fora da comparação) e `somar` junta sem refazê-las.

Conferência: teste novo em `tests/test_somar_referencias_iu_f102.py` (figuras sorteadas trocadas aos poucos, o memo e
as somas contra a conta inteira `_referencias_de_snap_inteiras`); no programa, 16 conferências no LAZER (14 mil pontos)
iguais. Medida no programa: referências da planta 24 → 4 ms; lançar pilar no TÉRREO (clique com o snap, alternado) P50 98–104 → 77–80 ms.
