## 20/12/2026 — JA.22: biblioteca de detalhes lida em segundo plano na partida

Notebook (20/12, main 8113dca, OBRA-7, 2 processos): Blocos de detalhes 1ª abertura 7,9 s e 3,2 s; da 2ª em
diante 0,55–0,61 s (JA.17). A 1ª ainda lia e validava a biblioteca de 22 MB na linha da tela.

- `estructo/desenho/detalhes_tipicos.py`: `copia_preparada(caminho)` devolve (chave do conteúdo, pickle da leitura
  estrita) e `guardar_copia(par)` guarda para o próximo `abrir`; a guarda do JA.17 vira um par só (`_COPIAS["par"]`),
  trocado de uma vez (a linha do executor não deixa chave e pickle de leituras diferentes).
- `JanelaPrincipal.preparar_biblioteca_em_segundo_plano` (mixin dos detalhes típicos): 4 s depois da partida, com a
  biblioteca ≥ 2 MB, um `ProcessPoolExecutor` de 1 processo (`spawn`, `preparar_processo_de_trabalho`: prioridade
  ociosa) lê a biblioteca; o retorno é só guardado. Chamado no `app.py` depois do `show` (testes e roteiros não
  disparam).

Testes novos: a cópia preparada serve sem ler o arquivo (oráculo: leitura estrita), arquivo mudado lê de novo, a janela
principal lê num processo de trabalho, biblioteca pequena não dispara. Sintética de 38 MB: 1ª abertura 1,99 s → a das
seguintes (0,32–0,41 s). Sem mudança de tela. Remedir no notebook.
