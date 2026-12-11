## 11/12/2026 — VI.10d9e: blocos sob a viga de equilíbrio dimensionados (BE2–BE4 da OBRA-4)

- `tqs/importar_ldf.py`: o bloco sem pilar sob uma viga apoiada direto nele lista o apoio na planta (D-1674) como
  pilar; o giro do bloco fora dos múltiplos de 15° vem do ANG do TQS / maior lado (D-1781).
- `modelo/blocos.py` (`secao_no_bloco`): a carga do apoio entra pela seção do pilar fictício do TQS (50 × 25) (D-1780).
- `fundacoes/blocos/processamento.py`: no bloco de uma estaca, o momento do apoio fica com a viga de equilíbrio (D-1780).
- `tqs/ida.py`: o apoio não vai como pilar; o bloco segue fora da ida.
- Oráculo: V3 de 4,00 m 20 × 50 entre dois blocos iguais: R = 0,2 · 0,5 · 25 · 4 / 2 = 5,0 kN (Nd 7,0); Mörsch
  T = 0,25 · Nd · (1 − a/b) com a do fictício. Testes: `test_tqs_apoio_na_planta.py` (4 novos).
- OBRA-4 × BLOCO.LST do TQS (Nk máx / mín, tf): BE2 33,5 / 30,0 × 34,3 / 31,4; BE3 45,6 / 38,1 × 50,9 / 44,8;
  BE4 82,4 / 75,1 × 83,8 / 76,6 (0,85–0,98). Armação: N2/N3 3 ø10 iguais ao TQS; fendilhamento Estructo
  5 ø5 C/15, 7 ø5 C/10, 7 ø6.3 C/10 (As 1,96 / 2,75 / 4,36 cm², nec. 1,70 / 2,32 / 4,18) × TQS 5 ø6.3, 5 ø8, 5 ø10
  C/15 (lateral 1,5 / 2,2 / 3,5). Recusados na obra 63 → 60.
- Pendente: o momento do apoio no Estructo é maior que o do TQS (BE4 43 × 18–33 tf·m; não entra no bloco de uma estaca);
  o BE1 (P901) segue recusado por BLO-06 com ℓb,nec/ℓb,disp = inf, de antes desta fatia.
