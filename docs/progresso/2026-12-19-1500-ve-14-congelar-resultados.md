## 19/12/2026 — VE.14: resultados guardados fora das coletas de ciclos

Frente VE (visualizador de esforços), retomada em 19/12 com a liberação do Eng. Rodrigo.

O que mudou:
- `coleta_lixo.congelar_resultados()`: marca o recongelamento (como a troca de projeto do M11). Chamada no `carregar`
  do visualizador quando um modelo é resolvido e no fim do `processar_global`, depois de guardar o resultado.
- Com recongelamento pendente, a coleta que o temporizador ia fazer já é a completa; o `gc.freeze()` sai antes da
  contagem dos 25 % (VE.13), para o congelado não contar entre os antigos (como no CPython).
- `tools/bench/medir_coletas.py`: 6º argumento `congelar=1` e as paradas acima de 100 ms na saída.

Medida (nuvem, 4 × pórtico + 04 + 06 da OBRA-7, 300 voltas, 3 rodadas alternadas): main 4 paradas de 0,9 a 1,9 s
(parcial de 1,4–1,9 s com os resultados novos e duas completas de 0,9–1,5 s); ramo 1 parada de 1,9–2,6 s (a completa
que congela) e as completas seguintes de 130–160 ms.

Testes: `test_resultados_guardados_congelam_uma_vez_depois_da_completa`, `test_resultados_sem_a_opcao_do_programa_nada_muda`
(test_abrir_sem_bloqueio_m11), `test_modelo_resolvido_e_arvore_sem_ciclos` (oráculo: a coleta completa depois de soltar
o modelo resolvido não acha nenhum objeto) e `test_carregar_marca_o_congelamento_so_quando_resolve`. O teste do M11 passa
a esperar a completa já na primeira coleta depois da troca de projeto (comportamento novo, mesmo critério).

Pendências: os restos da troca de combinação na 06-LAZER (~110 ms de CPU).
