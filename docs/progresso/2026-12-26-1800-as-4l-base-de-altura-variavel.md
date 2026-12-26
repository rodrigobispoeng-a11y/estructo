## 26/12/2026 — AS.4l: base do pilar de altura variável a partir das «Ligações do projeto»

- A coluna de altura variável do galpão, lançada como barra «Pilar», entra na lista das «Ligações do projeto» como base: seção do pé, placa centrada nela e esforços do pórtico. Antes, nenhuma
  barra «Pilar» aparecia ali, nem a de altura constante.
- Os dois lados do pórtico, espelhados, dividem um detalhe só. O detalhe calculado vai para o 3D com a placa e os chumbadores nas mesmas posições.
- A base recebe a reação do apoio: as outras barras de aço ligadas ao nó do pé (diagonal, contraventamento, escora) entram com a força e o momento delas, também no pilar do pavimento. Isso muda os
  esforços das bases já guardadas que têm outra barra no pé: «Atualizar esforços» mostra a diferença.
- Na calculadora, o campo «Mesa reta» da base diz se a mesa de fora fica a prumo ou se as duas se inclinam.
- Conferido à mão nos testes: seção e posição do pé nos três jeitos de lançar, estática da escora, reação do nó do pórtico, equilíbrio nos elementos finitos e chapa no 3D.
- Exemplo do galpão de altura variável da AS.4b, com 6 kN/m nas vigas: 8 bases num detalhe só (placa 260 × 560 × 25, quatro chumbadores de 1 1/4"), com 99 % nos chumbadores depois de «Ajustar até passar».
- Dependência nova: nenhuma.
- Hipóteses na D-3960. Pendência: ao juntar com a pilha das placas de base (#2539 e #2562), a leitura das barras na fundação passa a ser a de lá.
- Ok visual do Eng. Rodrigo em 26/12/2026, no cartão com as capturas.
