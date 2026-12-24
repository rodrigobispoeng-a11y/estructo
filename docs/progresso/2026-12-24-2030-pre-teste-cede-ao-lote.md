## 24/12/2026 — pré-teste cede a vez ao lote

- O que mudou: no passo «testes afetados» do `pre-teste`, quando alguma parte de lote espera máquina (job `queued` numa
  rodada «fila lote»), o pré-teste fica leve (só os de sempre e os testes do próprio PR, como na fila cheia) e, com até
  150 arquivos, roda inteiro na parte 1; as partes 2 e 3 saem antes de instalar as bibliotecas e o Python.
- Por quê: às 20h UTC havia 43 PRs `pronto`; os pré-testes ocupavam as 20 máquinas hospedadas e as partes dos lotes
  esperaram de 25 a 40 min. O lote roda a suíte inteira e as falhas dele acham o culpado.
- Testes: quatro novos em `tests/test_fila_ci.py`, que rodam o passo com `gh`, `python3` e `git` falsos.
