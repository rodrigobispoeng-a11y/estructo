## 25/12/2026 — VI.11g4: pilares esbeltos, faixas de parede e laje junto do furo como o TQS (D-3510 a D-3513)

Item: VI.11g4 (`docs/roadmap/23-vi.md`).

**O que mudou**
- D-3510 e D-3511: pilar retangular com 90 < λ ≤ 140 pelo pilar-padrão acoplado a diagramas N-M-1/r (NBR 6118, 15.8.3.3.4), com a fluência da 15.8.4
  somada ao M1d,A. Substitui o método geral da D-2021. Critério `pilares_esbeltos_nm1r` (sim); desligado, volta o método geral.
- D-3512: a faixa de pilar-parede com λ entre 90 e 140 é dimensionada pela mesma conta; antes era recusada.
- D-3513: na laje maciça, a malha ganha a barra entre o eixo da viga e o furo encostado nela. Critério `grelha_laje_ate_o_furo_encostado` (sim).
- Placar: em lance com λ > 90 sem «As nec.» na ASFOCS e com bitolas diferentes, a linha que conta compara o menor arranjo do Estructo na bitola do
  TQS; a das bitolas diferentes fica informativa (D-3510).

**Placar (TQS V26.8, na nuvem)**

| EST-OP-NUCLEO | Antes | Depois |
|---|---:|---:|
| Linhas fora da meta | 22 | 19 |
| As do P2, térreo (TQS 17,28 cm²) | 21,99 | 18,85 |
| As do P3, térreo (TQS 19,63 cm², 16 ø 12,5) | 24,13 | 19,63 na bitola do TQS; adotado 17,28 (22 ø 10) |
| P5, P8 e P13, lance 1 | não dimensionados | dimensionados |

- NIVEIS, GEOMETRIA-2, OBRA-PADRAO, LAJES, UNI2, JUSS e UNF: nenhuma linha diferente. FBO, que tem furo na borda: valores mudam pouco, as mesmas 7 linhas
  fora e o mesmo erro médio.
- TRANS-5, TRANS-16, CARGAS-16B, JUS2 e as protendidas não foram repetidas; o maior λ das que têm listagem de pilar é 49,8.
- Restam na NUCLEO: aço do P13 (bitola, VI.11g5), momentos pequenos de P5, P8 e P13 e cinco linhas de viga nos 13 pontos.

**Testes:** 1.086 de pilares, furos, paredes e núcleos e 2.793 da grelha e das lajes passaram.

**Recalcular:** obras com pilar ou faixa de pilar-parede de λ entre 90 e 140; lajes maciças com furo encostado em viga.
