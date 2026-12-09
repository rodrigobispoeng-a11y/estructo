## 07/12/2026 — Emissão real em lote (9 obras): o que parava a emissão inteira

- `desenho/gerar_folhas`: um detalhe que não monta (BOTANIQUE: desenho de reserva do TQS do P404 com a tabela de
  outros pilares, «marca repetida no elemento») parava o Gerar detalhamento da obra toda e nenhuma folha saía. Agora
  só o detalhe que o erro nomeia fica de fora, com o motivo no resumo; os outros montam (`_puxar_sem_os_que_falham`).
  A causa (reserva com pedaços da prancha) é da frente EO.2.
- `tools/emitir_obra.py`: aceita o `.estr` de uma rodada anterior no lugar da pasta do TQS e só gera e emite.
- Teste: `tests/test_gerar_detalhe_que_falha_07_12.py`.
