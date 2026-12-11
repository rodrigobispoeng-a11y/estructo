## 10/12/2026 — VI.10b3 (C3): ligação viga–pilar do pórtico igual à do TQS

- Medida antes (main 28699b6, vigas da OBRA-2 e da OBRA-3 × VGESFS do TQS, vãos com Mk+ > 10 kN·m, sem protendidas):
  a mediana do Mk+ Estructo/TQS caiu de 1,14/1,10 (5ª rodada, 06/12) para 1,02/1,03 com o trabalho do pórtico desde então
  (Modelo VI, VTN, D-1552). O desvio sistemático do C3 não existe mais; sobra dispersão (OBRA-3 Cobertura 1,25, casos C8).
- `tqs/criterios_pasta.py` + `tqs/edificio_pasta.py` (D-1660): LEPMOV, REDMOL e flexibilizar (CRITPOR) e REDMOL/LEPMOL
  da grelha (CRITGRE) lidos da pasta do TQS e levados à obra como sobrescritas do edifício (tela, `validar_obra`,
  `emitir_obra`). OBRA-2 (LEPMOV 3): ligações iguais às do .POR 150 → 250 de 255.
- `analitico/portico.py` (D-1661): a inércia da ligação leva Ecs(pilar)/Ecs(viga) (OBRA-3, 232 ligações a 0,842).
- Efeito no Mk+: pequeno (OBRA-2 mediana 1,024 → 1,023, p90 1,130 → 1,113; OBRA-3 1,030 → 1,032). Nas pontas em pilar de
  extremidade o M− do Estructo segue ~9 % menor (OBRA-2, mediana 0,91; família V49–V54 do térreo −5,6 × −6,8 kN·m) e nem
  a ligação rígida fecha (−6,1): não é a ligação. Próximo (VI.10b3b): resolver o .POR do TQS no solver do Estructo para
  separar modelo × carga.
- Testes: `tests/test_c3_ligacao_viga_pilar.py` (oráculos à mão: fórmula da D-188 com o LEPMOV lido e Ecs da 8.2.8).
