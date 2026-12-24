# PRE.16d — Consolo na fôrma do pilar pré-moldado (24/12/2026)

- **O que mudou:** o consolo sai nas duas vistas da fôrma do pilar, fundido com ele, tracejado quando fica atrás, com as cotas do lado em que aparece, o nível do topo e
  um corte por nível de consolos. A armadura do pilar, que leva a fôrma ao lado, mostra o mesmo.
- **Onde:** `geometria/consolo_na_peca.py` (projeção e arestas) e `aplicacoes/peca_pre_moldada_desenho.py` (prancha). O aviso PRE-15 deixa de dizer que o consolo não sai.
- **Corrigido junto:** no pilar em L, T ou U as arestas cheias e tracejadas das vistas saíam trocadas; as abas passam a ser cotadas no corte.
- **Conferência:** contas à mão nos testes (posições das arestas, cadeias de cotas, níveis e cortes).
- **Pendências:** D-2822 (pino, alça ou furo no lugar do consolo, consolo na lateral de viga).
- **Captura:** `docs/capturas/pre-16d-folha.png`.
