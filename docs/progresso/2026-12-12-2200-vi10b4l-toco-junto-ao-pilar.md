## 12/12/2026 — VI.10b4l: trecho curto da malha que chega a um pilar e continua dentro de uma viga (D-2024)

- O que mudou: `grelha._Gerador.sem_toco_junto_ao_pilar` tira da malha das lajes o trecho de menos de
  `grelha_toco_junto_ao_pilar` (critério novo, 1 m, hipótese da D-2024; só laje maciça: a nervura de travamento segue a D-2101) que termina na face de um pilar quando, logo
  depois do pilar, a linha segue dentro da laje e da faixa de uma viga que corre ao longo dela, como nos .GRE do TQS V26.
- 7 obras × .GRE: saem 11 trechos, todos ausentes no TQS (OBRA-3 Cobertura P101, P102, P109; obra B; obra C);
  nenhum trecho que o TQS tem sai. OBRA-3: P103 enrijecido −4,34 → −2,29 tf (TQS −2,16), VTN −8,77 → −7,06 (−7,01);
  Σ|enrijecido − caso 11| das 28 sapatas 12,77 → 11,95.
- Testes: `tests/test_grelha_toco_junto_ao_pilar_d2024.py` (novo); os 48 arquivos `test_grelha*` e os de critérios passam.
- Pendências: o limite entre 0,74 e 1,47 m não está medido (D-2024); resto do P8 (+0,72 tf no nó do Superior,
  V126/V902) segue na fila C5.
