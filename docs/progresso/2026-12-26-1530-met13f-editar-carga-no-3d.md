## 26/12/2026 — MET.13f: mudar a carga no 3D da ligação e reação nas barras presas

- Fila da MET.13e. O clique na seta, no arco ou no valor da carga abre ali um campo com o esforço da tabela. Enter aplica, Tab passa ao esforço seguinte (também aos que estão em zero e não têm seta), Esc ou o
  clique fora largam: o jeito das cotas da MET.36. A tabela continua guardando os esforços; o campo escreve nela como quem digita. Tela em `janelas/editar_carga_ligacao.py`.
- Vale na modelagem e na verificação (onde o resultado sai, como em qualquer mudança da entrada; o mesmo valor não o apaga), para a viga do outro lado sem trocar os campos e para cada barra da treliça.
- Depois de calcular, as barras presas mostram em marrom o que o resto delas aplica na ligação, no corte e nos eixos delas, com os sinais dos esforços; acompanha a parcela da carga e sai no memorial. Botão «Ocultar
  reações» ao lado do das cargas. Reação menor que 1 % da maior carga ou reação não se desenha. Cada ponta presa é um engaste na análise: a repartição entre as duas pontas do pilar é a desse modelo, e a dica diz isso.
- Cálculo: `nl.Etapa` e `lm.EtapaDaCarga` guardam as reações de cada etapa, e `lm.reacao` as reduz ao centro do corte. Nenhum outro resultado muda.
- Testes em `test_cargas_ligacao.py`: força e momento das reações, em volta da origem, contra os das cargas dadas, à mão, com uma e com duas pontas presas e com parte da carga; gestos no 3D; Esc não fecha a calculadora.
- Revisão independente: a seta de uma barra que já saiu da entrada não abre o campo, o destaque fica na carga do campo e calcular não desfaz a aproximação da vista. Capturas `met-13f-*`.
- Pedido do Eng. Rodrigo (26/12, 15h36 UTC): cargas e reações menores (dois terços) e transparentes, com os valores em letra menor e sem negrito; a que está sob o cursor fica inteira.
- Pendência: na modelagem, antes de calcular, a reação não aparece, porque com duas pontas presas ela depende da análise. Na placa de base, a pressão no concreto já faz esse papel.
