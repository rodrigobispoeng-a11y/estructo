## 15/12/2026 — VI.11z2 zona de negativos do apoio extremo entre os eixos efetivos (D-2323)

- Vigas: na mesa do negativo do apoio extremo (D-2305), os 13 pontos lidos entre os eixos efetivos dos apoios, como a
  VGESFS do TQS; o «a» segue com o vão de eixo a eixo.
- Critério novo `vigas_mesa_extremo_eixo_efetivo` (padrão sim). Roteiro novo `tools/bench/mesa_extremo_relger.py`.
- Obra-padrão: BCs das pontas extremas iguais ao RELGER 63 → 66 de 72; Transição V3 no P1 e Piso 2 V6 no P12 (as duas
  flexões que sobravam fora) passam a ter a mesa do TQS.
