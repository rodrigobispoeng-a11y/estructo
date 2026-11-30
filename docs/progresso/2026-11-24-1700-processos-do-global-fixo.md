## 24/11/2026 17h00 UTC — Processos do global: número fixo nas Configurações

**Pedido.** O Predator informa só cerca de 1,7 GB de memória livre, e a regra automática (D-560: ⌊0,6 × livre / 400 MB⌋)
caía para 2 processos. Com 6 processos (medição de 24/11) o global levou 1 258 s contra 2 614 s com 2, e a máquina seguiu
respondendo normalmente. Pelo cartão de decisão, o Eng. Rodrigo escolheu «Critério com número fixo».

**O que mudou.**
- `estructo/processos_trabalho.py`: `PROCESSOS_FIXOS` (1 a 15) e `processos_escolhidos(fixo, processadores, memória)`.
  O número fixo é usado como está, sem olhar a memória; 0 ou fora da faixa = regra automática de antes.
- `estructo/execucao_global.py`: `processos_disponiveis(fixo=0)` passa por `processos_escolhidos`.
- `estructo_ui/preferencias.py`: preferência `processos_global` (0 = automático), com validação. É da máquina, não do
  projeto, por isso fica nas Configurações (Arquivo › Opções › Geral) e não no arquivo de critérios do projeto.
- `estructo_ui/janelas/configuracoes.py`: caixa «Processos do global» na aba Geral, com nota.
- `estructo_ui/principal/processamento.py`: `processar_global` usa a preferência.

**Testes.** `tests/test_processos_trabalho.py::test_numero_fixo_das_configuracoes` (o caso do Predator: fixo 6 com
1 697 MB dá 6, automático dá 2) e `tests/test_configuracoes.py` (ida e volta da preferência e a janela).

**Pendências.** O Eng. Rodrigo escolhe 6 em Configurações e mede de novo o global.
