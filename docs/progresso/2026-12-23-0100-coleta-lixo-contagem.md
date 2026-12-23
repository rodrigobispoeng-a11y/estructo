## 23/12/2026 — Estabilidade: a contagem da coleta de lixo não derruba o cálculo em segundo plano

- **Defeito:** o temporizador da coleta contava os objetos com `len(gc.get_objects(k))`; a lista segurava a tupla que a linha do
  cálculo estava montando e o Python dava `SystemError: tupleobject.c`. Achado no pré-teste do #2011
  (`test_vista_espacial_com_a_passiva_gravada`), que não mexe nessa parte.
- **Correção (`coleta_lixo._objetos`):** a mesma contagem, sem outra linha rodar com a lista viva. Medido em 25 s: 855 erros
  antes, nenhum depois.
- **Testes:** `tests/test_coleta_lixo.py`, com as duas linhas em paralelo; falha com a forma antiga.
- **Dependências novas:** nenhuma.
