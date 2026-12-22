## 11/12/2026 — pré-teste só com os testes ligados ao PR

Aprovado pelo Eng. Rodrigo (11/12/2026, 03h35 UTC), seguimento do pré-teste em 2 partes (#1295).

Medido: os testes afetados (`tools/ci/afetados.py`) eram ~1.200 de ~1.480 arquivos em quase todo PR, porque os
módulos centrais chegam a tudo por importação indireta; o pré-teste repetia a suíte que o lote roda. Nos últimos 25
merges da main, os testes a até 1, 2, 3 e 4 importações do que mudou foram (mediana) ~70, ~190, ~480 e ~790 arquivos.

O que mudou: o pré-teste chama `afetados.py --profundidade 2` (o teste importa o módulo mudado, ou um módulo que o
importa). Mudança em configuração de teste/CI continua rodando tudo; o lote continua com a suíte inteira, e um lote
vermelho já roda só os arquivos que falharam em cada membro.
A fila que acha a trava ocupada tenta de novo por ~3 min antes de parar (o #1317 ficou fora de um lote assim).
`tests/test_fila_ci.py`: 1 teste novo.

Pendência: medir o pré-teste (relógio e minutos de runner) e a taxa de lotes vermelhos depois.
