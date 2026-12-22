## 20/12/2026 — VI.11c2c lista da meta apertada, 12 linhas medidas e canto do pilar girado (D-2368, D-2369)

- Placar: o relatório lista «Dentro da meta, fora da meta apertada» (`placar.calcular_com_apertada`), PR #1873.
- As 12 linhas de esforços da obra-padrão entre 2 % e 5 %: P1 ×3 (pilar em L do canto, «Fica»), P6 ×2, P8 ×3, P16,
  Piso 2 V2, Transição V5 ×2; maior diferença 0,49 kN·m. P6 e V5: cargas (roteiro novo `cargas_portico_regiao.py`) e
  rigidezes do pórtico iguais ao FOR0001.POR; causa aberta (D-2368).
- Geometria, Piso 1, V1 no P2 girado: o TQS prende ao centro do pilar por barra rígida o nó da viga a 7 mm da face e o
  nó da face da nervura que corta o canto (D-2369). Hipótese registrada; implementação atrás de critério é o próximo.
- Testes: `tests/test_placar_metas_apertadas_d2368.py` (novo teste com oráculo à mão).
- Pendências: D-2369 (implementar e medir), nó junto da face do P3, célula de borda da Atex, lance 1.
