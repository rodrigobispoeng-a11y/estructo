## 26/12/2026 — Revisão do código: mover, copiar, girar e espelhar

Pedido do Eng. Rodrigo (26/12/2026): verificação do código linha a linha em busca de erros, otimizações e melhorias.

Corrige o que ficava para trás quando um elemento, ou o edifício inteiro (Transformação global), mudava de lugar:

- Faixas de esforços editadas da laje ficavam na posição antiga. Fora da laje, a faixa não achava momento nenhum e saía com a armadura mínima.
  No giro que não é múltiplo de 90° elas saem, e a laje volta às faixas automáticas.
- Capitéis da laje maciça e lados com apoio articulado não andavam em nenhum dos comandos.
- Cubetas, capitéis, vigotas justapostas e direção das nervuras não giravam nem espelhavam.
- Molas horizontais do radier não trocavam de eixo no giro de 90°.
- Laje protendida: a RPU e a RTE não giravam; os cabos e as linhas de cotagem não andavam.
- Furo de viga: na viga espelhada ia para a outra ponta; copiado com a viga, continuava na original.
- Copiar com o dono junto: o impacto passa ao pilar copiado, o cabo à RPU e o reservatório às paredes e lajes dele.
- Inspeções e cortes do reservatório e a direção do tráfego no impacto do pilar.

A transformação da laje, que existia em três cópias, está agora em `estructo/modelo/em_planta.py`.

Também: negativo da nervurada bidirecional, quando as faixas das duas pontas do lado saem com a mínima, a camada mostra o maior dos dois
momentos (antes, o da primeira ponta). A armadura não muda.

Testes: `tests/test_transformar_em_planta.py`, com as coordenadas à mão, e `test_faixas_juntas_na_minima_mostram_o_maior_momento`.

Conferir: obra em que laje com faixa editada, laje nervurada, laje maciça com capitel ou laje protendida foi movida, girada ou espelhada
depois de lançada, e viga com furo que foi espelhada ou copiada. O comando não corrige o que já ficou fora do lugar: refazer a faixa, a
distribuição das cubetas ou o furo e processar de novo.
