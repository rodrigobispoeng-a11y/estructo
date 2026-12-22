## 15/12/2026 — IU.F101: laço do redesenho das figuras mais leve

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Achado: o redesenho por partes (`_desenhar_as_figuras_em_passos`) passa por todas as figuras a cada comando para decidir
quais ficam. No OBRA-7 LAZER são ~3.400 figuras (3.284 cubetas); fora o desenho das refeitas (~6 ms), o laço levava
~17 ms por pilar movido.

O que mudou (o resultado é o mesmo):
- o segmento de cada figura guarda só os dicionários em que ela gravou, como (índice, entradas): a figura mantida e a
  soma final não passam mais pelos cinco dicionários de cada cubeta;
- as partes lidas iguais às da figura anterior (as cubetas de uma laje) ficam no mesmo dicionário, só lido depois do
  desenho, e `partes_iguais` confere uma vez por dicionário;
- a visibilidade do modelo de vista sai uma vez por tipo de figura.

Medida (OBRA-7 LAZER, mover pilar, por comando): preparo 3,2 → 1,5 ms, plano 7,6 → 5,8, figuras mantidas 2,9 → 1,2,
soma final 2,7 → 0,4.

Conferência: com `ESTRUCTO_CONFERIR_PLANTA=1`, testes do M3, MS.2, M2b e IU.F98 e 243 comandos em 3 obras reais
iguais à planta inteira (retrato do MS.2).
