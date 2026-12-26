## 26/12/2026 — CN.3

**O programa volta a encerrar depois do Cancelar do processamento global.** Não muda cálculo, tela nem prancha.

- Defeito: às vezes o Cancelar voltava na hora, mas o programa não conseguia mais encerrar. Achado na revisão do PRE.10b3; existe na main desde o
  ES.6 (28/11), que passou a terminar os processos de trabalho sem esperar a tarefa.
- Causa: o processo terminado no meio da escrita de um resultado deixa na fila só o começo dele. A linha de controle do `ProcessPoolExecutor` fica
  lendo o resto, que não vem: o fim de arquivo só chega quando ninguém mais tem a ponta de escrita, e o próprio programa também a tem. Ao sair, o
  Python espera essa linha para sempre.
- Correção: `encerrar_processos` fecha a ponta de escrita depois de terminar os processos. Vale para todos os que o usam (global, fundações,
  pilares, emissão, fôrmas, esforços do pórtico). Saiu o segundo `shutdown(wait=True)`, que não esperava nada (o primeiro já solta a linha).
- Medida na nuvem, global de um edifício de 12 pilares cancelado entre 1,5 e 6,4 s: antes, 3 de 15 não encerraram; depois, 30 de 30 encerraram.
- Roteiro com resultados grandes (`tools/bench/cancelar_processos.py`): linha presa em 15 de 15 antes e em 0 de 40 depois.
- Testes: `tests/test_cancelar_sem_esperar.py` (metade de um resultado na fila, com um e com dois executores; falhavam antes).

Pendência: medir no Windows (`tools/bench/cancelar_processos.py 20 antes` e sem `antes`).
