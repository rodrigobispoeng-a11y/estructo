## 28/11/2026 — P.6d6: punção do pilar em L do modelo

- O que mudou: `do_modelo.secao_em_l` lê o L do CalcPunc (D29: bx, hy, tx, ty, orientação da reentrância) do polígono
  em planta alinhado (pilar «Em L» ou poligonal de 6 vértices), com a origem no CG da seção. No detalhe do L, a cadeia
  so | sr sai do eixo da faixa quando os textos cobrem barras (`_cadeia_livre`, a mesma busca do retângulo): o L tinha
  30 textos sobre os porta-estribos.
- Testes: 5 novos (L nas três orientações com o CG à mão, retângulo não é L, P5 «Em L» no modelo sem colisões).
  Punção do modelo, desenho e os testes do CalcPunc passaram.
- Pendências: U e T (o CalcPunc não tem; contorno pelo polígono circunscrito ainda por fazer), pilares girados.
