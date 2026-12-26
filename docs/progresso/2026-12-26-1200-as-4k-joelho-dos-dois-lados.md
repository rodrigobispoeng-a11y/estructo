## 26/12/2026 — AS.4k: joelho com viga dos dois lados do pilar

- A calculadora «Ligação metálica» aceita a segunda viga no joelho, com perfil, inclinação, nível e esforços próprios, na mesma análise da primeira. O painel da alma do pilar sente as duas.
- Os enrijecedores que cairiam juntos viram um par só, inclinado quando a água do telhado segue pelo pilar. Os parafusos que bateriam neles mudam de lugar.
- No 3D, os dois joelhos do mesmo pilar se montam juntos: criar, mudar ou apagar um refaz o outro, e as chapas do pilar aparecem uma vez só.
- «Ligações do projeto» junta os dois joelhos do pilar na mesma ligação, com os esforços da mesma combinação. As vigas iguais têm um detalhe só, e as diferentes, um para cada.
- O detalhe em DXF ganha o corte B-B na segunda viga quando ela é diferente. Vigas iguais ficam com um corte só.
- Teste mudado de propósito: o pilar com joelho dos dois lados, antes recusado com o motivo, agora se calcula. Continuam recusados a terceira viga no mesmo painel e o joelho junto de viga de outra ligação.
- Criar ou mudar um joelho que tiraria o do outro lado, ou pôr a terceira viga no mesmo trecho, é recusado com o motivo.
- O joelho que deixa de caber sai sozinho, com o motivo, e o do outro lado continua no 3D.
- Conferido à mão nos testes: simetria das duas vigas, retas das mesas, posição das chapas no 3D, cortante no painel com momentos iguais e contrários, e áreas das chapas do 3D iguais às do cálculo.
- Dependência nova: nenhuma.
- Pendências: AS.4l (base do pilar de altura variável a partir das «Ligações do projeto»); comparação com o CYPE Connect (D-3697).
