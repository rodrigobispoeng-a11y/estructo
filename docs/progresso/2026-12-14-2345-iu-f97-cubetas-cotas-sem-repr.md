## 14/12/2026 — IU.F97: cubetas e cotas sem o repr a cada comando

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Achado (perfil do mover pilar na OBRA-7): a cada comando, `figuras_das_cubetas` montava a chave de cada laje nervurada
com `repr(laje.nervura)` (milhares de vazios: ~2 ms por laje) e o redesenho das cotas por partes fazia `repr` de cada
cota (~300 no TÉRREO, ~4 ms).

O que mudou:
- `figuras_das_cubetas`: a chave guarda uma cópia (deepcopy) da nervura, feita só quando muda, e compara por igualdade
  (12× mais rápido que o repr). A mudança no lugar, sem comando, continua percebida
  (`test_cubetas_guardadas_seguem_a_laje`).
- `_repr_do_desenho` (estructo_ui/planta/lancamento.py): o repr de cada cota guardado pelo objeto (o comando troca o
  desenho alterado por uma cópia, `comandos.aplicar`).

Medida (OBRA-7, `figuras_das_cubetas` por comando, P50): TÉRREO 3,1 → 0,3 ms, LAZER 6,1 → 0,6, GARAGEM 6,4 → 0,6.
Igualdade: 124 comandos em 3 obras com `ESTRUCTO_CONFERIR_PLANTA=1` e o retrato do MS.2: 0 diferenças; testes da
planta, cubetas, cotas e nervuradas passam.
