## 04/12/2026 — IU.F3 vigia de travamento, edição mais leve e Selecionar sem captura

Pedidos do Eng. Rodrigo (04/12/2026): «verifique de forma geral as operações de edição», «a interface do estructo deve
ser extremamente fluida» (18h22 Cuiabá) e «elimine a captura automática no modelador quando somente a ferramenta de
seleção estiver ativada» (19h41).

- `estructo_ui/vigia_travamento.py`, ligada no `app.py`. Quando a linha da interface fica mais de 1 s sem bater, a
  vigia amostra a pilha dela e grava no registro de falhas quanto durou e onde estava presa.
  `ESTRUCTO_SEM_VIGIA=1` desliga a vigia.
- Varredura dos ~300 comandos no edifício do Rodrigo (12 MB) com a vigia a 0,1 s:
  - Mover um pilar levava 200 ms, e 2/3 disso era a conferência de todos os documentos de desenho em
    `atualizar_estado_do_projeto`. Agora `validar(memo_documentos=)` guarda a conferência de cada documento até um
    comando mexer em documento (`Historico.geracao_documentos`). O resultado é igual, na mesma ordem, e o pilar move
    em 70 ms.
  - Dados do edifício / Editar pavimentos levava 3,6 s, porque copiava o edifício inteiro só para listar os
    pavimentos. Agora copia só os pavimentos e abre em 0,3 s.
- Modelador: com o Selecionar ativo (sem comando, sem grip pendente e sem arrasto de vértice), o cursor é o ponto do
  mouse, sem captura nem marcador. Comandos, grips e arrastos continuam capturando.
- Testes:
  - `tests/test_vigia_travamento_04_12.py` (2)
  - `tests/test_conferencia_documentos_memo_04_12.py` (2)
  - `test_so_o_selecionar_nao_captura` em `test_capturas_j19.py`
  - Os testes de captura que moviam o cursor no Selecionar agora usam o comando Medir.
- Fila: Deformada e Visualizador da grelha levam 10 s e Análise › Processar 0,9 s, quase tudo em
  `revisoes.calcular_hash` (deepcopy + asdict do edifício) chamado por `grelha.gerar`, na linha da interface.
  Também ficam na fila o Esforços na alavanca (0,6 s) e os diagramas da viga (0,45 s).
