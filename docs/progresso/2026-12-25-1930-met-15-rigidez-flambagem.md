## 25/12/2026 — MET.15 e MET.10e: rigidez da ligação, flambagem das chapas e rigidez da base

- MET.10e: a força no chumbador mais tracionado passa de 14 % menor para 2 % maior que a do CYPE Connect. A causa era a rigidez da haste e a do concreto sob a placa (D-3058).
- `aco/rigidez_ligacao.py`: momento × rotação da ligação, já sem as barras, com Sj, Sj,ini e a classe pelo vão informado. Nos dois casos do CYPE, até 4 % maior, com os mesmos limites de classe (D-3230).
- `mef/flambagem.py`: fatores críticos e formas das chapas; abaixo de 3 reprova e abaixo de 15 avisa (D-3231).
- Calculadora: abas «Rigidez», com o diagrama, e «Flambagem», com o modo no 3D; vão da barra em «Análise». As notas de hipótese ficam na aba delas, e no memorial saem todas.
- Provas: seção e giro das barras à mão, barra sem ligação dá rígida, placa apoiada contra a solução de Bryan e os dois casos do CYPE.
- Pendências: um segundo caso de base no CYPE; limites da flambagem e a chapa de nó sem travamento lateral (D-3231).
- Revisor: a torção do pilar e o cortante com pouco momento davam «rígida» por engano. A torção deixou de ser descontada, e o caso em que o cortante domina sai como «não medida».
