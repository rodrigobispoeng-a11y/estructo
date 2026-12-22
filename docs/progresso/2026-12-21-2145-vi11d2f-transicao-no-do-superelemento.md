## 21/12/2026 — VI.11d2f: viga de transição no nó do superelemento (D-2440 resolvida)

- Critério novo `portico_vi_transicao_no_do_superelemento` (padrão 1 = TQS): no Modelo VI, a viga com pilar nascendo
  no vão (e a que termina no nó onde o pilar nasce) chega ao pilar pelo nó central de outra viga e pela P1 dela; sem
  outra viga, ou no canto em L, pela P1 própria em dobro. `modelo_vi.py`: `elo_no_central_da_viga` dividido em
  `_ao_no_central` e `_ligacao_p1_central` (mesmo resultado) e `transicao_no_do_superelemento`.
- Pórtico TRANS-5 na nuvem contra o FOR0001.RSX (VTN): 1º lance dos pilares e pontas das vigas da Transição dentro de
  2 % (eram 25–45 % abaixo). Plantas de cima sem mudança.
- Teste com oráculo do .POR/.GRE do TQS V25: `tests/test_portico_vi_transicao_no_do_superelemento_d2440.py`.
- Pendente: placar TRANS-5/16 no notebook; R mín da Transição no TRANS-16; VI.11b2.
