## 15/12/2026 21h00 — VI.11z10: travamento da treliçada partido nos degraus dos blocos (D-2334)

- Item: validação da obra-padrão (VI.11), V3 no P6 do Piso 2.
- Mudou: `trelicada.travamentos_dos_enchimentos(..., degraus=True)` parte a faixa sem bloco nas bordas dos blocos das
  outras colunas e segue cada degrau onde está livre (`_travamentos_em_degraus`); na grelha, a ponta da nervura
  limitada não cai na supressão da D-2308. Critério `grelha_trelicada_travamento_degraus` (padrão 1, como o TQS).
- Placar 41 (`obra-padrao/placar41`): reações das vigas 254 → 257/268 (D-1880 263 → 264), cisalhamento 287 → 288,
  esforços 569 → 570, VTN 497 → 498; V3 no P6 5,1 % → dentro.
- Pendências: V6 P12 R mín 11 %, V9 P16 6 %, V4 P5 7 % (G11 da nervurada L9), Transição V7 P8 e V5 Mk mín.
