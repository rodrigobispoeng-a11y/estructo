## 24/11/2026 — Revisão de otimização, item 5: fórmulas de material dos motores portados num ponto só

Item 5 da fila do diagnóstico de 23/11 (lição 50 do HANDOFF). Ramo próprio, empilhado sobre o item 4 (PR #591), por
decisão do Eng. Rodrigo em 24/11 («um ramo novo por item»).

- Ponto único: `normas/materiais_6118` ganha `NORMA_PADRAO` (NBR 6118:2023), `eci(fck, αE)` e `ecs(fck, αE)` com αE
  numérico; `concreto/ancoragem.fctm` passa a ser o `resistencia_tracao_media` do perfil 2023 e ganha `eta1(fyk)`,
  `eta3(φ)` e `fbd_eta1` (fbd com η1 dado).
- Passam a chamar o ponto único (antes tinham a fórmula escrita no módulo): `vigas/flexao.concreto` (fct,m),
  `vigas/els.modulo` (Eci, αi) e `els.ETA1`; `protensao_calculo.fctm`; `vigacalc/armacao.fbd` (η3) e a passiva (η1);
  `sapatas/flexao` (fct,m e fctd); SapataCalc `rules.fctm`, `ecs`, `fbd` e `ETA1`; MuroCalc `dimensionamento.fctm` e
  `ETA1`, `ancoragem.eta3`; blocos `armacao` e `poligonal` (ℓb dos tirantes, agora `armacao.lb_tirante_cm`) e
  `bielas.modulo_ecs`; FundaCalc `armadura` (fctd, 3 lugares) e `calculo.modulo_concreto`; `lajes/aberturas` (fctd).
  A fórmula do artigo de Araújo na pele dos blocos (CEB, não NBR) fica.
- Resultados: iguais até C50 em todos, e acima de C50 onde o módulo já usava a 2023. Mudam, sempre a favor da
  norma e da segurança:
  - acima de C50, fct,m pela 2023 em blocos, FundaCalc e no Eci de blocos e FundaCalc (antes só a expressão até C50);
  - ℓb dos tirantes dos blocos com o piso de 25φ (9.4.2.4) e o η3 (φ ≥ 32): 40,0 cm em vez de 38,0 em C50 φ 16;
    até C46 e φ < 32 o valor é o mesmo;
  - η1 do CA-60 na fissuração das vigas: 1,0 em vez de 1,4 (D-572, aberta; os demais motores já usavam 1,0).
- Testes: `tests/test_materiais_ponto_unico.py` (oráculos à mão de fct,m, Eci, Ecs, fbd e ℓb em C30 e C60; cada motor
  dá o mesmo que o ponto único de C25 a C90; guarda contra cópias novas das expressões de 8.2.5, 8.2.8 e 9.3.2.1).
  Rodada a seleção do item (sapatas, muros, blocos, estacas, FundaCalc, SapataCalc, vigas, protensão, treliçada,
  ancoragem, materiais, flechas e fissuração; 2 536 testes, os mesmos 2 526 de antes mais os novos): todos passam,
  sem mudar nenhum valor esperado.

Pendências: D-572; itens 6 a 11 da fila.
