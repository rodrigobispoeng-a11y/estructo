## 15/12/2026 — VI.11z7 peso próprio do pórtico pela seção (D-2330) e γ do TQS aplicado (D-2328)

- Pórtico: peso próprio das vigas γ·bw·h em cada barra deformável e dos pilares γ·A de nó a nó
  (`portico_pp_pela_secao`, padrão sim), como o FOR0001.POR do TQS V26. Antes, o volume sem os encontros: vigas 6 %
  abaixo do TQS e o 1.º lance dos pilares 20 % acima (desde o topo do bloco); os erros se compensavam com 25 kN/m³.
- D-2328 resolvida: o γ do CRESCRIT.DAT (2,5 tf/m³ = 24,52 kN/m³) passa a valer na obra importada.
- Roteiro novo `tools/bench/reacoes_grelha_pilares.py` (reações da grelha por pilar e por caso, Estructo × RSX).
- Placar 36 (`obra-padrao/placar36`): ΣFZ do PP +0,8 % → −0,18 %; reações das vigas 248 → 253/268 (D-1880 264/268);
  esforços 568/588; cisalhamento 286/294 (Piso 2 V5 vão 2 e Transição V5 vão 2 saíram por pouco); flexão 280/280.
- Pendência (lista «Rever pela norma»): o peso do pilar abaixo da base do pórtico sai do pórtico.
