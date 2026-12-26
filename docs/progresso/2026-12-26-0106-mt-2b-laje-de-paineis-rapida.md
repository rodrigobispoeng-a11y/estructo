## 26/12/2026 — MT.2b: comandos rápidos com laje alveolar e laje π

- Cada comando paginava de novo os painéis de todas as lajes. Agora a paginação fica guardada pelo valor do que a define (contorno, apoios, aberturas,
  seção, capa); só a laje que mudou é refeita (`estructo/geometria/guardados.py`, `estructo/modelo/alveolares.py`).
- O painel sem recorte se resolve com mínimos e máximos, sem o GEOS; a conta geral fica para pilar, abertura e laje inclinada. O contorno do painel pode começar
  noutro vértice, com as mesmas medidas; isso não conta como mudança na laje.
- Copiar uma laje de painéis custa menos: as listas de pontos saem sem o `deepcopy` ponto a ponto (`elementos._copia_de_pontos`).
- Pavimento com 48 lajes, na nuvem: abertura nova 537 para menos de 35 ms, mover viga (refaz 16 lajes) 540 para cerca de 75 ms, mudar a capa das 48 de uma vez 1.416
  para cerca de 125 ms.
- O resultado é o mesmo: `tests/test_alveolar_fluidez_mt2.py` compara o guardado com o feito do zero e o painel reto com a conta geral. Fora do repositório,
  20.000 lajes sorteadas contra o código de antes: os mesmos painéis e faixas; em uma, as faixas saíram noutra ordem.
- Medida: `tools/bench/medir_pre_moldado.py`. Pendência: mover viga e mudar a capa ainda passam de 50 ms na nuvem; medir no notebook.
