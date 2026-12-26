## 20/12/2026 — VI.11z40: flexão das sapatas isoladas como o DIMSAP.LST do TQS (D-2366)

- **O que mudou:** no motor do SapataCalc (`sapatacalc/structure.py`, isolada rígida) a S1 do CEB-70 recua
  `footing["s1_recuo"]` (o colar da trapezoidal) e, com `footing["flexao_pressao_bruta"]`, soma ao momento o do peso
  próprio da parte em balanço (`design.momento_do_peso`, espelho de `esforcos_corte`). `motor.projeto(flexao_tqs=...)`
  preenche as chaves a partir dos critérios novos `sapatas_s1_recua_colar` e `sapatas_flexao_pressao_bruta` (padrão
  «sim», como o TQS), lidos em `sapatas.processamento.flexao_tqs` (processamento global e janela de cálculo da sapata).
  Sem as chaves, o SapataCalc segue igual. Roteiro `tools/bench/sapatas_obra_desenho.py` (PNG dos detalhes).
- **Testes:** `tests/test_sapatas_flexao_tqs_d2366.py` (oráculo à mão: sapata 2,40 × 2,40 trapezoidal, M bruto na S1
  315,40 kN·m e 330,45 kN·m com o colar de 2,5 cm).
- **Medida:** placar 65 da obra-padrão (ramo sem o #1834): S6 As Y dentro; as outras sapatas seguem dentro.
  Edifício-exemplo: S6 e S8 passam de 16 ø10 para 11/10 ø12,5 (mesmo peso).
- **Pendências:** ok visual do Eng. Rodrigo (o detalhe das sapatas muda).
