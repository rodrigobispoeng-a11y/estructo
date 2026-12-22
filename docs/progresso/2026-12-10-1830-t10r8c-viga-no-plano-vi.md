## 10/12/2026 — T.10r8c: eixo da viga no plano do piso no Modelo VI (D-1560)

- Thread «Igualar o P304 e o P307 da OBRA-10 ao TQS». Empilhado no #1250 (IP.2k, D-1414).
- `portico.py`: no Modelo VI a barra da viga fica na cota do piso (sem o zc), como o FOR0001.POR do TQS (nenhum offset
  vertical). O `modelo_vi` deixa de criar os offsets «vi_laje_viga» (laje e viga no mesmo plano).
- Teste: `tests/test_vi_viga_no_plano_d1560.py` (sem offset vertical no VI; IV continua com −h/2; equilíbrio).
- OBRA-10 (caso 5 do TQS): base 1,07 0,96 0,97 1,07 1,03 1,00; topo 1,00 1,07 1,08 1,01 0,97 0,96. P304 e P307 dentro.
- Achado de comparação: o caso 1 do FOR0001.RSX é o pórtico com a viga de transição × 10 (D-1054); comparar pilares
  comuns com o caso 5 (VTN).
- Pendências: conferir na OBRA-9 e no EST-VI5-MACICA-V (VI.5); uz da base ainda 0,8 do TQS nos P302–P304 (laje L302
  sem o maciço no buraco no TQS, D-1413, conferência do Rodrigo).
