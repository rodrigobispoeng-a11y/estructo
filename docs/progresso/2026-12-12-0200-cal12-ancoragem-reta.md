## 12/12/2026 — CAL.12 calibração do detalhamento: ancoragem das barras de baixo no apoio extremo (D-2003)

- Item: fila da CAL.11, «grampos do pilar que nasce na V107» (OBRA-2).
- Achado: os 3x1 ø8 do TQS na V107 são grampos horizontais de ancoragem no apoio V802 (K4 = 1), não armadura do P101.
  O Estructo aceitava a ancoragem com a perna do gancho completando o ℓb,nec; o TQS e a 18.3.2.4.1 pedem o trecho reto
  no apoio até o ℓb,nec com gancho e grampos no que faltar.
- Mudou: critério `vigas_ancoragem_reta_no_apoio` (padrão sim, D-2003, hipótese conservadora), `ParametrosArmacao
  .ancoragem_reta_no_apoio`; grampo pela parte (ℓb,nec − t + c)/ℓb,nec de As,rst, barras com o gancho mínimo.
- Teste: `tests/test_ancoragem_reta_no_apoio_cal12_d2003.py` (oráculo à mão, apoio de 15 cm: 1 grampo ø10 C=116,
  gancho 15). Testes de vigas, critérios e detalhamento passando.
- Medido OBRA-2: vigas 4 728,9 → 4 748,8 kg (TQS 5 094,4); 5 vigas passam a ter os grampos do TQS, 12 ganham grampo
  que o TQS não tem. V107 continua sem grampos (ancoragem reta suficiente com 2 ø25).
- Medido OBRA-3 R02: 2 634,0 → 2 645,9 kg (TQS 2 689,4); V901/V902 iguais ao TQS (ø10, mesmas quantidades).
- Capturas: /mnt/project-files/estructo/cal12/ (V144, V17, V39, V107: antes × agora × TQS).
- Pendências: decisão do Eng. Rodrigo (D-2003) e ok visual; bitola dos grampos de ancoragem (ø10 × ø6,3 do TQS).
