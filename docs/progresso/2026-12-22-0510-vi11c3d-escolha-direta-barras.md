## 22/12/2026 — VI.11c3d: barras do negativo pela As do CG de cada arranjo e bitola do apoio ligada (D-2490)

- **Item:** VI.11c3d (fila da frente A: as 11 linhas de aço das vigas > 1 % da obra-padrão, bitola do apoio D-2436).
- **Achado (`tools/bench/bitola_apoio_relger.py --codigo`):** o CAD/Vigas do TQS não refaz o d′ em laço: fica com a
  primeira linha da tabela de arranjos cuja área cobre (1 − tolerância) da As calculada com o CG dela mesma. Com a
  bitola maior do apoio (D-2436) e 3 %, 274 de 277 negativos do RELGER com as barras do TQS (eram 233).
- **O que mudou:** `dimensionamento._escolha_direta` (negativo, tabela do TQS e espaçamentos do TQS), também na escolha
  da bitola do apoio; critério novo `vigas_d_escolha_direta` (ligado); `vigas_d_bitola_unica_apoio` ligado;
  `vigas_d_tolerancia_barras` 2,5 → 3 %.
- **Medido (sem a 2.ª passada de 3 casas):** aço das vigas a 1 %: obra-padrão 272 → 278/281, geometria 126 → 130/132;
  nada mais muda.
- **Testes:** `tests/test_vigas_escolha_direta_d2490.py` (Cobertura V6 da geometria, contas à mão); os testes de
  padrão da D-2435 e D-2436 com os padrões novos.
- **Pendências:** Tipo V8 no P9 (pede 3,2 %; a ponta da Piso 1 V3 da geometria recusa 3,1 %), ponta direita da Piso 1
  V4 da geometria (4 ø10 do TQS), Piso 2 V5 vão 5 positivo +1,5 %.
