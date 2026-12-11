## 11/12/2026 — IU.F35 cópia de recuperação leve

- Pedido do Eng. Rodrigo: tudo quase instantâneo em obras grandes. A cópia de recuperação (a cada 5 min com alteração)
  parava a tela da OBRA-7 por ~6 s na nuvem (~10 s no notebook): `asdict` do projeto inteiro, validação e JSON de
  180 MB na linha da interface.
- `arquivo_provisorio.para_partes`/`para_texto`: os documentos de desenho (37 de 53 MB da OBRA-7) vão de um texto
  guardado por identidade, com a regra do `memo_documentos` (a janela renova quando `Historico.geracao_documentos`
  muda); o resto do projeto vai para o JSON com uma marca no lugar de cada documento, trocada pelo texto guardado com
  o recuo da linha. Marca repetida num texto do projeto cai no caminho inteiro. Coletor de ciclos parado durante a
  montagem (1,5 → 0,95 s). `gravar_texto` grava os pedaços sem juntá-los.
- Janela: «incompleto» vem de `Historico.problemas` (sem validar de novo); o temporizador grava o arquivo noutra linha
  e adia 2 s se o botão do mouse estiver apertado (arrasto no meio); salvar e nova cópia esperam a gravação.
- Medido na janela (OBRA-7, nuvem, depois de mover um pilar): 6,3/6,8/5,9 s → 2,7 (1ª)/0,9/0,7 s na tela, mais
  0,2–0,7 s de disco fora da tela; arquivo com o mesmo sha-256 da main.
- Teste com oráculo: o texto antigo (`json.dumps(para_dicionario(...), indent=2)`) byte a byte, com dois edifícios,
  documento trocado, comando que mexe em documento e marca num texto do projeto
  (`tests/test_copia_recuperacao_leve_iu_f35.py`).
- Pendências (fila da fluidez no HANDOFF): o salvar do `.estr` ainda serializa os documentos inteiros a cada vez;
  `titulos_planta.caixa_das_plantas` e `estilos_plotagem.todos()`; `marcar_emendas` com `somente`; abrir 44 s.
