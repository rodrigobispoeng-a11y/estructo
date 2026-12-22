## 19/12/2026 — GR.9 Lajes de rampa nos níveis da laje inclinada do desenho da grelha

- A laje com duas ou mais vigas inclinadas na borda (desnível ≥ 5 cm; `planta.laje_em_rampa`, o critério da hachura da
  rampa) sai nos níveis da laje inclinada do PARGRE do TQS: barras no 84 (cor 3, medida na tela no GR.6), rígidas no
  85 e o trecho de 1 cm no 86 (cores 2 e 1 em hipótese, D-2343); textos no 233. A grelha segue plana (D-1673).
- Conferido no FOR0005M.GRE da OBRA-4 (03-TIPO_01): a L8005 «INC» é laje inclinada na grelha do TQS (1.230 barras
  com as pontas em cotas diferentes). Importada no Estructo, a L8005 sai como rampa: 60 linhas no 84.
- `desenho_grelha.lajes_inclinadas`, `montar(..., lajes_inclinadas)`, `planta.laje_em_rampa` (a hachura da rampa
  passou a usar o mesmo `_vigas_da_rampa`). Teste: tests/test_desenho_grelha_gr9.py. Captura:
  tools/bench/capturar_gr9.py <pasta do TQS> 03-TIPO_01 <saída>.
- Pendências: ok visual do Eng. Rodrigo; GR.10 conferir 85/86 e o 84 da L8005 no GRE0005.DWG no notebook.
