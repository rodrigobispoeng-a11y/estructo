## 11/12/2026 — VI.10b3l (OBRA-2, Cobertura): carga da grelha das lajes na VPROT101 como o TQS (D-1933, D-1934)

- D-1933: na grelha, a ponta de viga apoiada numa viga com divisor de torção próprio menor que
  `grelha_divisor_torcao_vigas` fica contínua (a D-1930 do pórtico, agora na grelha). A V123 chegava rotulada à
  VPROT101 («TOR 0,01») e se pendurava na quina da L102: barra de laje x = 14,35 20,4 → 0,5 kN (TQS 1,1).
- D-1934: a grelha da transferência ao pórtico leva também o pilar que nasce em viga, pela descida, como a «carga
  estimada nas vigas de transição» do TQS (P107 na V124: 9,5 tf na barra 43 do FOR0004M.GRE). A carga fica na barra da
  viga e não sobe ao pórtico pela laje. Critério `grelha_transferencia_pilar_nascendo_viga` (padrão 1). Circulação da
  laje em volta do P29 74 → 96 kN (TQS 113); V124 junto da V801 30 → 97 kN (104).
- Carga da laje na V801 no pórtico (barras 568/570 do .POR, caso 5): main 65/24, agora 52/31 kN; TQS 66/43. VPROT101 no
  VTN: P29 −358/−376 → −368/−385 (TQS −353/−371), vão +336 → +345 (+348), P8 −212 → −216 (−231) kN·m.
- A faixa 0,35 junto da viga (D-1085, aberta, padrão 0) fecharia o resto da laje (115 × 113 kN; 69/47 × 66/43) sem mexer
  no momento da VPROT101 (P29 −366/−383): mantido o padrão.
- Teste: `tests/test_grelha_cobertura_obra2_vi10b3l.py` (5 testes, oráculos à mão).
- Pendências: VI.10b3m (P29 de rigidez/torção da protendida no pórtico; P8 e barras 571/574). Scripts na nuvem:
  privado/VI10/C3/b3l/.
