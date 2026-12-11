## 11/12/2026 — D-1558: mesa colaborante sem o limite da viga vizinha, como o TQS (critério)

- Comparação da mesa barra a barra entre o FOR0001.POR do TQS e o pórtico do Estructo em quatro obras (OBRA-9 R02,
  WELINGTON, RAQUEL, OBRA-3): o TQS usa b1 = 0,1·a e não aplica o b1 ≤ 0,5·b2 nem o b3 ≤ b4 da NBR 6118 14.6.2.2.
- Critério novo `portico_mesa_meia_distancia` (padrão 1 = NBR, sem mudança de resultado; 0 = como o TQS). Barras T iguais ao TQS: 21 → 29 de 45. Vale também
  na grelha (mesa do pórtico, K.3d7a).
- OBRA-9 em Modelo IV: a mesa não explica o P205 nem o RY do P12 (−11,86 → −11,84 mm). V205/V207/V211 já retangulares.
- Testes: `tests/test_mesa_meia_distancia_d1558.py` (4); portico_espacial, D-1056 e os ligados a critérios passam.
- Pendências: D-1559 (vão a pelo trecho deformável, toco além do apoio, vigas sem mesa no TQS); padrão do critério com
  o Eng. Rodrigo; causa do P205/P12 fora da mesa.
