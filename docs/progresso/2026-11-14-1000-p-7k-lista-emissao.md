## 14/11/2026 — P.7k Lista de emissão: folha vazia, puxar detalhes, salvar aguardando emissão

DOC-18:
- **Folha vazia:** já nascia vazia e «Em edição» na lista de emissão. A dica do diálogo agora explica o fluxo.
- **Puxar detalhes:** na aba da folha, «Puxar detalhes…» filtra por pavimento e categoria (por exemplo, as vigas
  do Tipo) e lista com caixas de marcar os detalhes que ainda não estão em nenhuma folha.
  - A ordem é a da folha: pavimentos de cima para baixo, os sem pavimento no fim; dentro de cada pavimento, categoria
    e nome em ordem natural.
  - Tudo entra numa diferença só (`arvore_detalhes.puxar` → `montagem.montar(..., ordem=...)`), desfeita com um Ctrl+Z.
  - O que não couber é avisado, para ir a outra folha.
- **Tabela geral de aço:** é a relação da P.7d (D-265), já desenhada em toda folha com ferro.
- **Salvar folha:** a folha em edição e com vistas passa a «aguardando emissão» (`emissao.salvar_folha`), pela
  alteração da lista de emissão (pilha das configurações). A emitida segue a revisão (P.7g). A folha vazia não salva.

Testes: `tests/test_lista_emissao_p7k.py`. A ordem e as posições do oráculo foram calculadas à mão no docstring do teste.
Capturas: `docs/capturas/P7k-dialogo.png` e `P7k-folha.png`.

Pendências: criar a folha seguinte automaticamente para o que não coube (hoje o sistema só avisa).
