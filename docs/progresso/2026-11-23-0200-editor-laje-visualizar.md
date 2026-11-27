## 23/11/2026 — Editor de armaduras de lajes: Visualizar, Faixas e seletor de plantas

Pedidos do Eng. Rodrigo (22/11/2026, 21h40 a 21h47 Cuiabá), editor de lajes do TQS como referência.

- Grupo «Visualizar» (só vista, o documento não muda; `estructo/lajes/visualizar.py`):
  - «Armaduras» liga e desliga os ferros e o nível 220; na montagem da treliçada também as vigotas e os tipos delas.
  - «Faixas»: as faixas de esforços da planta, com «Momentos positivos» ou «Momentos negativos» e «Barras em x» ou
    «Barras em y» (as quatro combinações); rótulo ao longo do lado maior da faixa.
  - «Diagramas»: as barras de laje da grelha na direção escolhida, encadeadas por alinhamento, vermelho onde m < 0 e
    ciano onde m > 0 (zero interpolado entre estações), um valor por trecho de mesmo sinal (o de maior módulo),
    envoltória de ELU (em cada estação, a combinação de maior módulo).
- Grupo «Faixas»: Explodir, Juntar faixas, Cortar faixa, Restaurar e Propriedades, por clique na faixa da vista; o comando
  de domínio é o da janela «Faixas de esforços» (`lajes.edicao_faixas`), com desfazer na janela principal.
- Seletor «Planta» no topo do editor: armaduras positivas, negativas, montagem da treliçada e punção/cisalhamento de
  cada pilar do mesmo pavimento; trocar grava a edição e reabre o editor na planta escolhida.
- `VistaDocumento`: `ocultar_objetos(filtro)`, `mostrar_sobreposicao(nome, s)` e `captura_clique`.
- Testes: `tests/test_editor_laje_visualizar.py` (7). Capturas `docs/capturas/ARM-laje-*.png`.

Pendências: a planta de armaduras segue a faixa editada só ao detalhar de novo; janela «Dados de armadura de flexão» do
ferro de laje; ferramentas de armadura (dividir, unir, mesclar); persistência das ferramentas de seção do pilar.
