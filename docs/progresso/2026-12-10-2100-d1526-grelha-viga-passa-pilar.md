## 10/12/2026 — D-1526: viga que passa pelo pilar com o eixo fora da seção se apoia nele na grelha

- `analitico/grelha.py`: `_estacao_na_largura` dá a estação do apoio (projeção do centro no eixo) para a viga que passa
  pelo pilar com a largura cobrindo o centro ou entrando ≥ 1 cm na seção (as regras D-1523/D-1525 do pórtico); a ponta
  encostada fica de fora (D-1433). `_mola_g7_circular`: eixo fora do círculo → Capo = Lapo = diâmetro, como o .GRE do
  TQS da OBRA-9 (antes, mola sem fórmula e bloqueio).
- Teste `tests/test_grelha_viga_passa_pilar_d1526.py` (oráculo: conta à mão + KRX = KRY do .GRE).
- OBRA-9: P26 −4,35 → −4,10 mrad (TQS −2,01). D-1524 segue aberta (parcela da laje no P26 e descida da V211).
