## 26/12/2026 — PRE.10b1: fundações, punção e flechas pela envoltória das etapas de montagem

- Radier, brocas, tubulões, punção e planta de cargas passam a usar o pior entre a estrutura acabada e cada etapa. A combinação traz o nome da etapa que governou.
- Na interação solo-estrutura, cada etapa tem o próprio modelo; blocos, tubulões e sapatas são verificados e armados com o pior. A bacia de recalques segue com a estrutura acabada.
- A flecha da viga pré-moldada ganha uma linha por etapa, contra L/350, na memória.
- Sem etapas nada muda. O modelo da bacia, calculado sem as etapas, não é reaproveitado pela janela da interação. Etapa sem nome ou com nome repetido é recusada.
- Hipóteses em D-3616. Fora: flecha das lajes e perfis de aço.
- Testes em `tests/test_etapas_nos_resultados_pre10b.py`: a etapa com a permanente dobrada tem de dar o mesmo que o edifício acabado com o dobro da carga; a flecha, conta à mão.
