## 15/12/2026 — IU.F99: uma volta de vizinhas nas vigas refeitas

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Achado (perfil do comando, OBRA-7 TÉRREO, depois do IU.F98): as figuras das vigas eram o maior pedaço do cálculo do
comando (~34 ms). A conta das vigas perto do que mudou (M3, `refeitas_de` em `estructo/planta.py`) montava a figura
das refeitas com duas voltas de vizinhas em volta: num pilar movido, 37 a 46 das 69 vigas do pavimento entravam na
conta para refazer 6 a 15.

O que mudou: uma volta só. Tudo o que a figura de uma viga lê das outras (encontro, recorte pela de prioridade maior,
faces vistas, tracejado sob a face de outra) fica a menos de 0,6 m dela, e o que muda esse pedaço da vizinha é uma
viga que também chega ali, a menos de `MARGEM_VIZINHANCA` (1 m) das refeitas: já entra na primeira volta.

Conferência: com `ESTRUCTO_CONFERIR_PLANTA=1` (a conta por partes é comparada com a conta inteira a cada comando),
os testes do M3, MS.2, M2b e IU.F98 passam, e 243 comandos em 3 obras reais (mover/grip/apagar/desfazer de pilares e
vigas) saem iguais à planta inteira, sem nenhuma divergência.

Medida (39 pilares movidos no TÉRREO da OBRA-7, nuvem): figuras das vigas P50 26,4 → 15,5 ms. Total por comando:
ver o PR.
