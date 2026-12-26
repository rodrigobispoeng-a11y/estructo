## 24/11/2026 — Editor de armaduras: revisão geral do ferro inteligente

Pedidos do Eng. Rodrigo de 24/11/2026 (manhã), com as capturas do editor de vigas e de pilares.

O que mudou:
- Cota da ponta solta acompanha o grip da ponta (`estructo/desenho/pecas_do_ferro.py`, achada pela geometria: linha
  de cota, chamadas, tiques e valor); chega na face → a cota sai.
- Faixa de estribos: só os grips da faixa quando o estribo não tem a forma desenhada; arrastar a ponta refaz a
  quantidade (n·s constante) e os textos da faixa (quantidade, espaçamento, comprimento entre parênteses), centrados
  na faixa nova; o espaçamento digitado na janela «Editar ferro» faz o mesmo.
- Delete: com dois ferros da mesma posição, sai só o escolhido e a chamada dele; sem conjunto, sai a chamada inteira e
  o valor do croqui encostado.
- Grip no pilar: a barra não vai para «fila de fora» (fila só nas vigas) e só os textos do próprio ferro andam
  (o «288» do pé-direito e o texto dos estribos ficam).
- Juntar: as duas linhas da chamada e as cotas das pontas que deixam de ser pontas saem; o ferro novo vai para uma
  fila livre, levando as cotas que ficam.
- Viga calculada: apagar ou inserir ferro grava a edição (`juncao.MODO_APAGAR`/`MODO_INSERIR`) e refaz o detalhe pelo
  cálculo, com a seção transversal correspondente.

Varredura automática (todos os detalhes do edifício-modelo: 27 vigas, 24 pilares, 12 fundações, 9 lajes, 1 escada;
cerca de 1.900 operações de Delete, grip da ponta, ponta da faixa e juntar) achou e corrigiu:
- pilar: a faixa não refazia a chamada comum do estribo e do grampo («N2 N3 / 24 ø 5 C/12», conjunto N2|N3);
- bloco: a chamada inteira num texto só no corte («4 N1 C/15») não acompanhava a faixa;
- laje: o grip levava o nome da laje («L3») centrado na barra;
- pilar e muro: juntar deixava a chamada da seção com a posição que sumiu («4 N3 ø 12.5» → «4 N1 ø 12.5»);
- laje: juntar ø 5 (CA-60) com ø 6.3 (CA-50) dava ferro inválido (ø 6.3 no 60A): o novo leva o aço da bitola maior;
- viga: o Det. F e o Corte F dos furos não gravavam conjunto (o grip da barra do furo levava as cotas «10 15 10»).
Sem achado: Delete em todos os tipos, grip na escada. Estacas: os ferros só da relação ficam num nível escondido; o
Delete do desenho da estaca leva o conjunto inteiro (conferido).

Testes: `tests/test_ferro_inteligente_24_11.py` (19), `test_conjunto_geradores` ajustado (com outro ferro da mesma
posição, o Delete leva só o escolhido, pedido de 24/11). Testes relacionados do editor passando.

Depois (24/11/2026, 10h24 a 10h25, pedidos do Eng. Rodrigo):
- «Ao inserir um furo na viga [no editor de armadura], o programa travava e fechava»: reproduzido (o Inserir furo roda
  o processamento global duas vezes; a janela de andamento ficava filha da principal sem referência do Python, com a
  linha do cálculo dentro, e a memória se corrompia: «malloc(): unaligned tcache chunk»). A janela fechada agora sai
  de vez, com a linha terminada (`processar_global`); teste `test_janela_de_andamento_sai_de_vez_depois_do_global`
  (falha sem a correção).
- «C=» da viga e do pilar acompanha a barra esticada: no croqui esquemático (C da aplicação) o C anda com a medida
  real do grip; o texto «C=» do conjunto, mais perto do ferro, passa ao comprimento novo.
