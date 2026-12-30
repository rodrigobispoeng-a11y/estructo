## 30/12/2026 — CI: vigia de teste preso

- A rodada de lentos das 03h35 (já com 2 processos, sem falta de memória) chegou a 71 % às 04h04. Às 04h06 os dois
  processos travaram esperando um processo filho no Windows: `test_varredura_comandos`, no visualizador da grelha, e
  `test_limpar_edificio::test_processar_gerar_e_limpar_nao_deixa_nada`, no `ProcessPoolExecutor` de
  `execucao_global`. O faulthandler escreveu a pilha aos 10 min, mas o processo não saiu, e o runner ficou preso até o
  limite de 210 min.
- `tests/vigia_trava.py`, que o `tests/conftest.py` carrega, age 10 s antes do `faulthandler_timeout`. Vale o mesmo
  limite de hoje e também o `-o faulthandler_timeout=` da rodada longa. O vigia:
  - escreve o nome do teste, a pilha de todas as linhas e os processos python da máquina. De todos saem PID, pai,
    início e memória. A linha de comando sai só para os processos da rodada (o pytest que abriu o worker e os
    descendentes dele), com a pasta do repositório e a do usuário trocadas e com valor de token, chave ou senha
    apagado, porque o repositório e o log são públicos;
  - mata, com TerminateProcess no Windows ou SIGKILL no Linux, só a árvore do próprio teste e depois o próprio
    processo. A árvore é montada pelo pai e pela hora de início, para que um PID reaproveitado no Windows não puxe
    outro programa. Sem `taskkill /T`.

  O xdist acusa «worker crashed» com o nome do teste e segue com os demais.
- Nenhum teste passa a ter limite menor que antes: quem passava de 10 min já caía pelo faulthandler. O teste
  `tests/test_vigia_trava.py` prende um teste num processo filho de 120 s e confere quatro coisas: a rodada termina
  em menos de 60 s, o relato e a pilha saem, o vizinho passa, o filho morre e um python de fora da árvore continua
  vivo. Outros testes conferem a árvore (com um órfão de PID reaproveitado), a rodada e a limpeza da linha de comando.
- Antes dos lentos, o workflow lista os python.exe abertos (`tests/vigia_trava.py` como programa), só com PID, pai,
  início e memória. É só diagnóstico.
- Pendência: na próxima trava no notebook, ler o relato do vigia no log para achar a causa.
