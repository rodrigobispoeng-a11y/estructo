## 26/12/2026 — CN.3

**O programa volta a encerrar depois do Cancelar do processamento global.** Não muda cálculo, tela nem prancha.

- Defeito: às vezes o Cancelar voltava na hora, mas o programa não conseguia mais encerrar. Achado na revisão do PRE.10b3; existe na main desde o
  ES.6 (28/11), que passou a terminar os processos de trabalho sem esperar a tarefa.
- Causa: o processo terminado no meio da escrita de um resultado deixa na fila só o começo dele. A linha de controle do `ProcessPoolExecutor` fica
  lendo o resto, que não vem: o fim de arquivo só chega quando ninguém mais tem a ponta de escrita, e o próprio programa também a tem. Ao sair, o
  Python espera essa linha para sempre.
- No Windows (medido no notebook, Python 3.13.3) o defeito também acontece, por outro caminho: o pipe é de mensagens, e a linha fica à espera de
  uma mensagem que sumiu com o processo. Além da ponta de escrita do programa, sobra ali a que o `multiprocessing` guarda para o processo que
  ainda está abrindo, perdida quando ele é terminado antes de a buscar.
- Correção: `encerrar_processos` fecha a ponta de escrita depois de terminar os processos, cancela a leitura no Windows (`CancelIoEx`) e espera a
  linha terminar, até 2 s. Vale para todos os que o usam (global, fundações, pilares, emissão, fôrmas, esforços do pórtico). A espera também
  evita marcar como interrompida a tarefa cujo resultado a linha está entregando, o que a derrubava com `InvalidStateError`.
- Medida na nuvem, global de um edifício de 12 pilares cancelado entre 1,5 e 6,4 s: antes, 3 de 15 não encerraram; depois, 30 de 30 encerraram.
- Roteiro com resultados grandes (`tools/bench/cancelar_processos.py`), linhas presas: Linux, 15 de 15 antes e 0 de 40 depois; Windows, 10 de 40
  antes, 3 de 40 só com a ponta de escrita fechada e 0 de 80 com a correção inteira.
- Testes: `tests/test_cancelar_sem_esperar.py`.

Pendência: o Cancelar não foi repetido dentro do programa no Windows, só pelo roteiro.
