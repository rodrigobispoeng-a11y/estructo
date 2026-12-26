## 26/12/2026 — PRE.10b2: γz e esforços de cada etapa de montagem nas telas

- «Estabilidade global» ganha um quadro com a estrutura acabada e cada etapa: maior γz, pior deslocamento no topo e situação. A linha escolhida diz de quem são as
  tabelas, o gráfico polar e a explicação. A etapa sem vento nem desaprumo, ou que não monta, diz o motivo.
- O visualizador de esforços oferece «Pórtico na montagem (Etapa n)», com as cargas e os coeficientes da etapa e só as peças de pé no modelo 3D.
- Corrigido no visualizador, em qualquer edifício: a lista de pisos trazia o pavimento-tipo uma vez só, e, com o tipo no topo, os diagramas dos andares repetidos não
  apareciam. Agora cada repetição é um piso da lista.
- A explicação do γz usa γf/γf3 = 1,4/1,1 também nas etapas, como no edifício acabado, a favor da segurança perante o 1,20 da etapa.
- Testes em `tests/test_etapas_nas_telas_pre10b2.py`: o γz do quadro é o do dimensionamento e a normal na base do pilar da etapa sai de conta à mão. Capturas pelo
  `tools/bench/capturar_pre10b2.py`.
