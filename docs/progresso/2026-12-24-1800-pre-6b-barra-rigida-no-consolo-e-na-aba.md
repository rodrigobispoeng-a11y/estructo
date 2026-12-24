## 24/12/2026 — PRE.6b: a viga pré-moldada apoia no consolo e na aba, e não no eixo

**O que mudou**
- A viga pré-moldada passa a assentar a 0,6667 do consolo ou da aba, ou no meio da área de apoio no topo, ligada ao eixo do apoio por barra rígida no pórtico (modelos IV e VI) e na grelha (D-2837). O pilar recebe
  a reação vezes a distância, e o vão da viga encurta. Critério novo: `pre_moldados_ponto_de_apoio`.
- A viga que recebe outra na aba, no consolo ou em metade do topo torce, com 15 % da rigidez elástica (D-2839).
- A carga por metro entre o eixo e o ponto de apoio desce nele, e os diagramas guardam até o eixo o valor do ponto de apoio (D-2838).
- O consolo é dimensionado com a maior força no ponto de apoio, em cada combinação, entre a barra rígida da grelha e os diagramas de cálculo, que vêm do pórtico.
- O pilar em que a peça assenta deixa de apoiar a laje, que chega só à peça e passa pelo consolo, em critério ligado de fábrica (D-2837).
- A flecha aceita momento concentrado na ponta da barra.
- Sem viga pré-moldada, os resultados não mudam; só a flecha com momento concentrado bem na ponta da barra, antes recusada, passa a sair.

**Oráculos** (`tests/test_apoio_rigido_pre6b.py`): à mão. Momento no pilar R · 0,4667; momento no vão w · 7,0667²/8; torção na viga de apoio R · 0,2333/2; soma das reações com a laje, 48 + 139,2 kN; subida do vão com a
carga além do apoio, M · L²/(16 · E · I).

**Oráculo que mudou de vão:** em `tests/test_consolo_global_p12e1c2.py`, a carga concentrada junto do pilar supunha a viga apoiada nos eixos. Com o apoio no consolo, a parte do pilar de fora sai dos momentos no vão de
8 − 2 · 0,4667 m, refeita à mão no teste. As reações da carga uniforme ficaram iguais (16,8 kN). Os dois testes que trocam a reação por um valor fixo agora trocam a leitura nova.

**Achados durante o trabalho:** a linha da laje em cima do ponto de apoio ia direto ao pilar na transferência e no modelo VI, e o consolo perdia 22 % da reação no exemplo do teste; corrigido, com teste.

**Revisão independente:** a 1ª rodada achou o consolo sem os esforços horizontais do pórtico (72,8 contra 95,6 kN no exemplo) e a punção sem o desconto da viga que chega pela barra rígida. Corrigidos, com testes. A 2ª achou o consolo
15 % abaixo da peça articulada quando a outra ponta dela assenta no topo do pilar, no eixo; corrigido, com o oráculo de 77,05 kN. A 3ª achou o mesmo defeito, de até 7 %, com a viga desenhada só até a face desse pilar; corrigido com o
reparo que o revisor já tinha testado, e com teste. A 4ª achou o consolo do pilar do meio sem a laje dele (75,3 contra 98 kN) quando a linha da malha cai fora do eixo: a linha na largura do pilar passou a contar nos dois
consolos. A 5ª achou, na planta girada, a laje ligando a ponta da peça à face do pilar, com o momento dele invertido em 6 de 64 plantas. A causa era a mesma dos achados anteriores com laje: ela apoiava na peça e no pilar ao mesmo tempo.
Com o pilar fora do apoio da laje, o momento bate com o R · e à mão, com teste em 7 plantas e nos modelos IV e VI. A 6ª
achou que a regra não atuava com a viga desenhada mais de 5 cm além do centro do pilar (consolo com até 4 kN no lugar de 72) e que tirava do pilar a laje em balanço com o contorno no eixo da viga; corrigidos, com testes.
A 7ª achou a borda da laje ligando a peça ao pilar quando ela passa da ponta da viga; corrigido na grelha e no Modelo VI, com testes. A 8ª aprovou, com as ressalvas escritas na D-2837.

**Pendências**
- Conferir no EST-PRE-01: a mola P1 fora da ponta assentada, os 15 %, a carga do trecho rígido, a laje junto do pilar e o limite de 5 cm da laje além da face de fora dele.
- PRE.6c (calculadora do αR), PRE.6d (seção, capa e fck reais), PRE.6e (articulação ao dividir e unir vigas).
