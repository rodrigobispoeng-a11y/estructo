## 12/12/2026 — VI.10b4j: fundações da OBRA-3 com o pórtico enrijecido (D-2022)

- O que mudou: `pilares_do_modelo.acoes_das_fundacoes` (novo) monta a envoltória de sapatas e blocos como o grupo ELU2
  do TQS: pórtico com a transição enrijecida («(transição enrijecida)», `combinacoes_do_enrijecido`) e VTN, somados
  ao elástico. Critério novo `fundacoes_envoltoria_elastico_com_transicao` (Sapatas), padrão sim = o elástico continua
  (conservador, revisor); não = como o TQS, só o P-Δ no elástico. Cartão ao Eng. Rodrigo (D-2022 aberta). `sapatas.processamento.combinacoes_das_sapatas` (e `tensoes_base`) e `blocos.processamento.processar`
  passam por ela.
- OBRA-3 R02 (28 sapatas): S2 N 24,2 → 28,2 tf (TQS 28,4 com o peso), S21 9,7 → 13,1 (12,6), S12, S16 e S5 sobem como
  o TQS; aço igual nas 28 (com o padrão não: S3 y 7,00 → 6,89, TQS 7,60; SB2 y 16,59 → 4,38, TQS 4,38). D-2022.
- Testes: `tests/test_fundacoes_transicao_enrijecida_d2022.py` (novo) e os de critérios, VTN, pilar nascendo, sapatas,
  blocos e global (213 passam); revisor: padrão conservador até a decisão.
- Pendências: P8 no enrijecido acima do TQS (9,18 × 7,64 tf); descontinuidade do motor da sapata no SB2 (ELU6 do
  elástico); S17/S26 com área comprimida < 2/3; broca e recalques só com o elástico.
