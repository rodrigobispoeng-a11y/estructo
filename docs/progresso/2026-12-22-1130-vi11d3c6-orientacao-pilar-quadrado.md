## 22/12/2026 — VI.11d3c6: orientação do arranjo do TQS no pilar quadrado (D-2456)

- **Item:** VI.11d3c6 (pilares do modelo-padrão de cargas especiais: P11 L6 +22 %, P1/P5 L2 +11 %).
- **Medido (notebook, só leitura):** os esforços da combinação que governa batem com o TQS (N +1 a 3 %, Mx +3,5 %);
  o TQS-Pilar usa só a ELU2 com γf 1,4 em tudo, como o modelo importado (γg favorável 1,4, D-2235). Nos 7 quadrados
  assimétricos o TQS usa sempre as faces de lado H paralelas a x.
- **O que mudou:** `faces_do_arranjo_tqs` na seção quadrada (D-2456); placar dos pilares esperado 268 → 269/271.
- **Pendências:** P1/P5 L2: momentos do empuxo no nó do Subsolo (My base do L2 61,4 × 50,1 kN·m; L1 base 3–8 % menor).
