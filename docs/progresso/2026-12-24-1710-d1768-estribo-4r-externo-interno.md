## 24/12/2026 — D-1768: estribo de 4 ramos do TQS com externo e interno

- Item: importação da armadura das vigas do TQS (OBRA-15, protendidas).
- O que mudou: o estribo de 4 ramos com o lado de cima sobreposto entra como um externo fechado (N) e um interno (N + 1),
  como na tabela do TQS; detalhe, corte, tabela e 3D já sabiam desenhar o conjunto de 6 ramos e passam a aceitar o de 4.
- Testes: `tests/test_tqs_estribo_4r_externo_interno_d1768.py`, com as tabelas do TQS como oráculo.
- Pendência: ok visual do Eng. Rodrigo.
