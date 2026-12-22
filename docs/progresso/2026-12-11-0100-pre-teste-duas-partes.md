## 11/12/2026 — pré-teste em 2 partes

Seguimento da fila sempre em lote (#1290): os pré-testes disputavam os 20 jobs hospedados com o lote.

Medido antes (10/12, 18h–01h UTC, `testes.yml`):
- lotes verdes: 9 a 14 min quando as 8 partes começam juntas; com disputa, a última parte começou 9 a 24 min depois
  da primeira e o lote levou 19 a 34 min;
- pré-teste: ~25 min de relógio e 60 a 90 min de runner por PR, porque os testes afetados quase sempre são a suíte
  inteira (~1190 de ~1250 arquivos; só PR de documentação roda pouco).

O que mudou: o pré-teste roda em 2 partes (antes 4), com 60 min de limite por parte. Mesmo custo em minutos, metade
dos jobs ao mesmo tempo, para as partes do lote começarem juntas.

Pendência: medir depois (atraso da última parte do lote e duração do lote; tempo do pré-teste até o PR entrar na fila).
Se o pré-teste continuar a suíte inteira, a próxima melhora é limitar os afetados aos importadores diretos.
