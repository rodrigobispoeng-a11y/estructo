## 07/12/2026 — VI.10 (9ª rodada): aço de cada posição das vigas pela bitola (NBR 7480)

- Achado da OBRA-2 (V104): estribos de ø5 num vão e ø6,3 noutro; o aço dos estribos era um só, tirado da bitola
  do pórtico (ø5 → 60A), e o Detalhar parava com «V104 N3: ø 6.3 não é bitola nominal do 60A (NBR 7480)».
- `ArmacaoViga.aco_de` troca o aço escolhido pelo que tem a bitola da peça quando ele não a tem
  (`ferros.aco_da_bitola`: ø6,3 só em CA-50, ø5 só em CA-60; ø8 e ø10 mantêm o escolhido). Reforço de furos, forma do
  furo no detalhe e pino dos estribos no 3D pelo mesmo critério.
- Teste: tests/test_vigas_aco_da_bitola.py (oráculo: diâmetros nominais da NBR 7480:2022).
- Sem mudança de desenho para vigas que já detalhavam (o aço só muda onde antes o Detalhar parava).
- Pendente: confirmar a OBRA-2 passando do detalhamento de vigas na próxima rodada VI.10.
