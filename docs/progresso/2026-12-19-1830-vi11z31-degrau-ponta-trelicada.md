## 19/12/2026 — VI.11z31: degrau da ponta na treliçada, como o TQS (D-2359)

- **Item:** obra-padrão × TQS, fila da frente A, item 3 (linha x = 4,8625 do P7 e canto do P1 na treliçada L1).
- **O que mudou:** critérios `grelha_trelicada_travamento_degrau_ponta` (padrão 1) e
  `grelha_trelicada_travamento_ate_a_viga` (padrão 0); `travamentos_dos_enchimentos(..., pontas=, ate_a_viga=)`: a
  sobra da ponta de uma coluna mais curta vira degrau mesmo abaixo da folga; o degrau da coluna da ponta sem vigota
  segue até a viga (desligado: placar 60 tira 3 momentos do P1 da meta). `cargas_gre_planta.py --tol` (3 casas exatas com 0,0004).
- **Testes:** `tests/test_travamento_degrau_ponta_d2359.py` (oráculo à mão); `test_travamento_degraus_d2334` sem mudança.
- **Medido:** Piso 2, cargas de barra de laje ≠ .GRE 24 → 18 no padrão (15 com os dois critérios). Placar 61 (`obra-padrao/placar61`): metas iguais ao 59; placar 60 com os dois (`placar60-ate-a-viga`): esforços 1593/1596 (P1).
- **Pendências:** o P1 com `grelha_trelicada_travamento_ate_a_viga` ligado; a escala das cargas da treliçada (1 unidade da 3.ª casa nas vigotas e faixas, D-2359 «Fica»).
