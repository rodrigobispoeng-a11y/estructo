## 09/12/2026 — OBRA-3 R02: folha das vigas protendidas com os cabos do TQS

- `tqs/cabos_vigas.py`: na importação, os cabos do PRO####E.DXF e a tabela do PRO####T.DXF vão para as vigas
  protendidas (`Viga.protensao_tqs`), pela altura e pelo comprimento (D-1339).
- `protensao/cabos.documento_dxf`: com `protensao_tqs`, o detalhe dos cabos usa o cabo do TQS e as cordoalhas da
  tabela; a linha da tabela de protensão da prancha é a do TQS (`tabela.linha_do_tqs`).
- Folha própria «Armação de vigas protendidas» logo depois das vigas do pavimento (código ARM-VIG, assunto com a
  terceira linha «Vigas protendidas», como a 016 da entrega); sem OBSERVAÇÕES, como as vigas.
- OBRA-3: VP101 com o C1 (7 cabos de 3 Ø12,7) agora sai com a elevação; a VP102 (C2, 4 cordoalhas) não cabe na face
  26 × 30 com os espaçamentos das placas dos critérios (a entrega desenhou 3).
- Fila: notas da protensão e detalhes de ancoragem da 016 (biblioteca), VP102.
- Testes: tests/test_vigas_protendidas_tqs_09_12.py.
