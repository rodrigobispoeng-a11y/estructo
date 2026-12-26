## 29/11/2026 — Q.5k6 multiplicador 1,25 da malha distribuída (D-705)

- Decisão do Eng. Rodrigo: «Sim, critério com padrão 1,25» (D-705 decidida).
- Critério `blocos_mult_malha` (1,25; 1,0–1,5); `ParametrosBlocos.mult_malha`; `armacao.necessidades(..., mult_malha)`
  aplicado no processamento (bloco comum e flexível). Só a malha uniforme dos blocos fora de grade (D-437) muda.
- B1 do escritório com Nd = 3000 kN: malha x 20 ø12,5 C/12 → 24 ø12,5 C/10; malha y 17 ø16 C/11 → 14 ø20 C/14.
- Teste `test_multiplicador_da_malha_d705` (As × 1,25 nas duas direções; distribuição e faces iguais).
- Captura: `docs/capturas/Q.5k6-malha-1-25.png` (antes e depois).
