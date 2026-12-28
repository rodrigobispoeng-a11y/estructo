## 26/12/2026 — AS.4j: emenda, chapa de topo e chapa simples na viga de altura variável

- A calculadora «Ligação metálica» aceita a viga de altura variável na chapa de topo, na viga soldada, na chapa simples e nas duas emendas. Escolhe-se a mesa que fica reta e, na emenda, como segue o outro lado.
- As mesmas ligações entram como macro no 3D, com a chapa na altura que a viga tem ali e a mesa inclinada na posição real.
- «Ligações do projeto» lê a altura e a inclinação de cada ponta, agrupa os nós iguais, usa os esforços do pórtico e importa o detalhe para o 3D. Duas barras alinhadas viram emenda, não cumeeira.
- O detalhe em DXF corta a mesa inclinada e a alma na linha de ruptura.
- A viga na mesa inclinada de um pilar de altura variável aparece na lista com o motivo «joelho de pórtico». A tala reta só vale sem quebra na mesa (D-3695).
- Teste mudado de propósito: a recusa do pilar de altura variável com viga na mesa agora indica o joelho; na alma, ele passou a ser aceito.
- Conferido à mão nos testes: altura e furos no plano da ligação, equilíbrio dos esforços com a mesa inclinada, posição das chapas no 3D e medidas lidas do projeto.
- Exemplo do galpão de altura variável com a viga partida a 4 m do pilar: 8 emendas num detalhe só, com 3 % de uso, governadas pelas soldas.
- Mudou no perfil soldado de altura constante: a chapa, a cantoneira e a tala agora descontam o filete da alma, como a macro do 3D já fazia. A sugestão nova já respeita isso. Uma chapa simples
  ou cantoneira guardada antes, justa entre as mesas (22 de 428 perfis soldados), passa a pedir nova sugestão de medidas ao recalcular.
- Botões e campos numéricos desabilitados ficam cinza em todas as telas.
- Dependência nova: nenhuma.
- Pendências: AS.4k (joelho com viga dos dois lados do pilar e base a partir das «Ligações do projeto»).
- Ok visual do Eng. Rodrigo em 26/12/2026, no cartão com as capturas.
