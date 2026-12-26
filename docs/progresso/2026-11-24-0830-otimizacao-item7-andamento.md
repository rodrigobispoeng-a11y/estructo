## 24/11/2026 08h30 — Revisão de otimização, item 7 (complemento): andamento na medida de desempenho

- O que mudou: `tools/medir_desempenho.py` escreve no terminal cada etapa (abrir, planta por pavimento, global,
  emissão) e, no global, o passo e feitos/total no máximo a cada 15 s (`relator_do_global`, no `aviso` do
  `execucao_global.executar`). Motivo: o Eng. Rodrigo rodou a medida no Predator e o terminal ficou mudo por minutos,
  parecendo travado.
- Teste: `tests/test_medir_desempenho_andamento.py` (troca de passo, intervalo, fim do passo, total indeterminado).
- Pendências: a medida no Predator continua com o Eng. Rodrigo.
