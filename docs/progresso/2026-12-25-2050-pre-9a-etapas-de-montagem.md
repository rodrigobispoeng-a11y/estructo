## 25/12/2026 — PRE.9a: regiões e etapas de montagem no modelo

- O edifício pré-moldado guarda regiões e uma tabela de etapas: até que piso cada região está montada e até que piso está solidarizada, com a fração de cada carga além do peso
  próprio e o desaprumo.
- O edifício de cada etapa é deduzido do modelo, sem copiar dados: pilares cortados no último piso montado, pavimento-tipo dividido onde a situação muda e vigas ainda não
  solidarizadas articuladas em todas as cargas.
- Sugestão inicial com até dois pavimentos ou 12 m sem solidarizar (NBR 9062, 11.2.2).
- Avisos PRE-24 (etapa sem vento nem desaprumo), PRE-25 (viga sem o apoio montado), PRE-26 (altura sem solidarizar) e PRE-27 (sem região).
- Nenhum cálculo usa as etapas ainda (PRE.10) e a tela vem na PRE.9b. Projetos sem etapas gravam o mesmo arquivo de antes.
- Hipóteses em D-3614. Testes em `tests/test_etapas_montagem_pre9.py`, com contagem à mão.
- Revisão independente: achou o eixo do pilar inclinado cortado, a ligação que muda numa repetição só, e consolos, fundações, escadas e cargas com ids quebrados na etapa. Corrigido, com testes.
