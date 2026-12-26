## 06/12/2026 — LP.5b: edição dos cabos em planta das lajes protendidas

Frente «Lajes protendidas», fatia LP.5b (thread «Editar os cabos em planta das protendidas»), empilhada no PR da LP.5a
(#1039).

O que mudou:
- `lajes/edicao_cabos.py` (novo, sem Qt): inserir/remover ponto, grip de vértice, inserir/remover intermediária, cabo
  avulso, obstáculos do pavimento (pilares, aberturas e furos das lajes), desvio em furos e pilares (NBR 6118
  20.3.2.4–20.3.2.6, cabos do feixe empilhados a 5 cm, dois cabos por dentro do pilar), alturas do cabo pela elevação
  e interferências (cruzamento nas 2 direções, sobreposição de 20.3.2.3).
- `CaboLaje`: `intermediarias`, `alturas` e `alinhamento_editado` (arquivo e validação); consistência acusa
  interferências e sobreposições; a dica mostra «Interm n» e «Avulso».
- `lajes/cabos_planta.py`: «Gerar todos» grava as alturas e desvia (critério); desenho da intermediária.
- Critérios novos `lajes_prot_folga_furo`, `_folga_pilar`, `_inclinacao_desvio`, `_cabos_no_pilar`,
  `_desviar_ao_gerar`.
- Editor, aba Cabos: Dados cabo, Inserir cabo, Inserir/Remover ponto, Desviar em furos e pilares (botão a mais que o
  TQS), Inserir/Remover intermediária ligados; cabo escolhido com grips nos vértices; duplo clique altera os dados;
  Parâmetros de cabos com «Círculo/Interferência» (vermelho) e «Sobreposição» (magenta); número do cabo sai do meio só
  quando ali cruza outro cabo. 2 ícones novos (lp_dados_cabo, lp_desviar_cabos).
- D-1233 (hipóteses); próxima dúvida D-1234.

Testes: `tests/test_lajes_protendidas_edicao_cabos.py` (oráculos à mão: desvio de um cabo no furo, feixe empilhado,
pilar com 2 cabos por dentro, interferência e sobreposição) e 3 testes novos em `tests/test_lajes_protendidas_editor.py`.

Pendências: conferir D-1233 no TQS (edifício EST-… com RPU nas 2 direções, furo e cabo avulso); cotas dos cruzamentos
e Linhas adicionais na LP.6; Vista espacial na LP.8.
