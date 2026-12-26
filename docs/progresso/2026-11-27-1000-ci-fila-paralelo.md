## 27/11/2026 10h00 (Cuiabá) — CI mais rápido e fila de mesclagem

Pedido do Eng. Rodrigo (27/11/2026): «praticamente todas as frentes estão ocupadas rodando o CI; como podemos agilizar
isso?». Aprovados os itens 2 (paralelizar a suíte) e 4 (fila de mesclagem por prioridade, um PR por vez com a main
atualizada) da proposta do coordenador.

Diagnóstico (rodadas do `testes.yml` de 27/11):
- a suíte já rodava em paralelo (`-n 3`, 4 runners no Predator): PR ≈ 19 min de pytest + 40 s dos seriais + 1 min 20 s
  recriando o ambiente; main ≈ 24 min (chegou a 46–137 min com os runners disputando a máquina);
- o que mais custava era a repetição: a main quebrada pelo #632 fez todo PR falhar e rodar de novo, e cada frente
  ficava parada esperando o verde para mesclar à mão; PRs na fila do runner esperaram até 50 min.

O que mudou:
- `tools/ci/venv_ci.py` (novo): ambiente Python do CI reaproveitado na pasta de ferramentas de cada runner, com chave
  pelo hash dos requisitos e da versão do Python (sem reinstalar a cada execução).
- `.github/workflows/testes.yml`: `--dist worksteal` (o processo livre pega testes dos outros; o fim da suíte deixa de
  rodar num processo só), `--maxfail=10` no PR (PR quebrado libera o runner cedo), número de processos ajustável pela
  variável do repositório `PYTEST_N` (padrão 3), entradas `escopo`/`pr` no `workflow_dispatch`, passo «fila de
  mesclagem» ao fim de toda execução.
- `tools/ci/fila.py` (novo): fila de mesclagem. PR com `pronto` (fora de rascunho, sem `fila-conflito`), ordem
  `prioridade` e depois número; mescla (squash) só PR verde cujo ramo já contém a main atual; os outros entram na vez um
  de cada vez (a fila traz a main para o ramo e dispara o CI «fila PR #N»); conflito vira rótulo `fila-conflito` e
  comentário; depois de mesclar, a main roda só lentos e seriais (o resto passou na mesma árvore).
- `tests/test_fila_ci.py` (novo, 22 testes): a regra da fila caso a caso com uma API falsa; a chave e o reaproveitamento
  do ambiente.

Tempos medidos: ver a tabela no PR.

Pendências: conferir a 1ª rodada no Predator; se a máquina folgar, subir `PYTEST_N` para 4 na variável do repositório
(sem PR); runner extra na nuvem só para os testes sem tela, se ainda faltar velocidade (item 3 da proposta, não
aprovado agora).
