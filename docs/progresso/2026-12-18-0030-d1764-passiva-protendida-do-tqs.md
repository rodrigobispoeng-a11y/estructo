# 18/12/2026 00h30 — D-1764: passiva das protendidas pelo desenho do TQS (opção)

- `protensao.processamento`: `passiva_do_tqs`, `armadura_tqs_da_protendida`, `_passiva_do_tqs`; a passiva da
  protendida com desenho do TQS sai do desenho (igualada: o desenho da primeira do grupo).
- Critério novo `protensao_passiva_do_tqs` (Vigas: protensão), padrão ligado.
- Testes: `tests/test_protendida_passiva_do_tqs_d1764.py` (4).
- Pendências: reemitir OBRA-14 037+ e conferir se os grupos igualados passam a sair num detalhe só.
