## 10/12/2026 — Revisão D1: consumo de aço avisa o detalhe que ficou fora, em vez de contar 0 kg

Lote 1 da revisão do código (item D1), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC.

- `estructo/consumo.py`: o resumo de aço de cada detalhe passa por `_resumo_do_documento`; uma falha vira
  `ErroAcoDoDetalhe` com o motivo. `consumo_do_edificio` registra o detalhe em `Consumo.detalhes_fora`
  («V2: KeyError: ...») e no arquivo de registro, em vez de somar 0 kg calado. `consumo_por_elemento` também registra.
- `relatorios_resultados.aviso_detalhes_fora`: as páginas Consumo de materiais, Resumo de materiais e Avaliação
  prévia mostram «Aço de N detalhe(s) fora da soma» com os nomes. Sem falha, nada aparece (página igual).
- Sem mudança de número quando nenhum detalhe falha.

Teste: `tests/test_consumo_detalhe_fora_d1.py` (oráculo à mão: V1 100 kg × 2 repetições = 200 kg; V2 com erro fica
listado e fora da soma). Falhava na main. Também passam test_quantitativos_planta, test_resumo_materiais,
test_comparacao_edificios e os de relatórios.

Pendências: a Central de avisos da janela não recebe esta lista (o consumo é calculado só nas páginas de relatório).
