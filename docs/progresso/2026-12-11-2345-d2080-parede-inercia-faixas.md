## 11/12/2026 — Pilar-parede com torção aproximada: inércia das faixas nas cargas verticais, como o TQS (D-2080)

- Achado da thread do arranjo dos pilares da OBRA-7: nas paredes 25–30 × 351 o momento no eixo forte das verticais
  saía 4 a 6 vezes menor que o do TQS com a mesma normal.
- Medição no .POR/.RSX do TQS V26 (pasta privada): o momento que cada piso põe na parede já era igual; a rigidez
  EI = (Mi − Mj)·L/(2·|Δθ|) das barras «W» (pilares «DSC 1») no eixo forte é 1,00 × 0,8·E·I nos ventos, ~3,6 nos VTN
  (MULAXI 3) e ~12 nos principais (área × 10); barras «P», fora do plano e paredes de uma faixa ficam 1,00.
- Regra: I_vert = fA·Σ Aₖ·dₖ² + f·Σ Iₖ com as faixas da torção laminar (`estructo/pilares/inercia_faixas.py`): o
  pilar-parede como feixe de faixas com a área × fA e a inércia × f. Critério `portico_parede_inercia_faixas` (1);
  campo `BarraAnalitica.inercia_faixas` (fora do texto do hash quando vazio) para o VTN refazer com o MULAXI.
- OBRA-7, P12 (tf·m, topo/pé do lance): principal 0,12–3,59 226,6/211,2 e 3,59–7,01 221,1/185,6 × TQS caso 1
  222,2 e 204,9 (antes ~40 e 80/22); VTN 129/110, 137/88, 123/98 × TQS caso 12 133/130, 120/93, 106/83. P10 VTN
  108/89, 117/71, 107/85 × 114/114, 96/84, 86/73.
- Testes: `test_portico_parede_inercia_faixas_d2080.py` (7, oráculo de Steiner: n faixas dão 1 − 1/n² e 1/n²).
- Pendências: sobra de ~1,5 % na rigidez medida e o Iyz das seções em L/U; o pé dos lances de baixo da P10 (114 × 89).
  Na main, a laje L8008 da OBRA-7 tem uma barra de grelha de comprimento nulo em z 3,59 (ZeroDivision em
  `cargas._distribuir` e S2-BARRA-NULA no solver): contornada à mão na medição, fica para a frente da importação.
