## 25/12/2026 — MET.14h: mísula, joelho e cumeeira de galpão

- Segundo bloco do catálogo de ligações do Tekla (`docs/inventario/ligacoes-tekla.md`). A calculadora «Ligação metálica» ganha o joelho de pórtico e a cumeeira ou viga quebrada, com a viga inclinada.
- Joelho: chapa de ligação em pé, deitada no topo do pilar ou na diagonal do canto; parafusado ou soldado; ponta do pilar reta, inclinada ou contínua, com chapa de fechamento; enrijecedores, diagonal do painel e nervura na sobra da chapa.
- Cumeeira: chapas na bissetriz ou em pé, com inclinações diferentes de cada lado, parafusadas ou soldadas numa chapa só.
- Mísula cortada de um perfil ou de chapas soldadas, embaixo, em cima ou dos dois lados.
- Detalhe em DXF: inclinação da barra, comprimento da mísula, mísula como peça única com o perfil de origem e corte paralelo à chapa quando ela é inclinada. Corrigida a chapa solta quase deitada, que saía com a medida projetada.
- Conferido à mão: posição da mísula, plano da chapa na diagonal e na bissetriz, reações com a viga inclinada e o binário entre os parafusos e a mesa da mísula (90 kN·m, a 3 %, com chapa que não faz alavanca).
- Hipóteses na D-3350.
- Pendências: comparar com o CYPE Connect. O Fit haunch (51) passou para o MET.14i.
- Revisor, primeira rodada: cotas do corte A-A erradas com a chapa inclinada ou a viga muito inclinada, cumeeira abrindo como viga reta, nervura e ponta inclinada passando para a ligação soldada e aço da mísula cortada. Corrigidos, com teste.
- Mudar a inclinação, a posição da chapa ou da mísula refaz as medidas sugeridas, como já fazia o desnível.
- Pedido do Eng. Rodrigo (25/12, 19h22 BRT), conferir as soldas onde o perfil encontra chapas inclinadas: o cordão era desenhado como se o encontro fosse sempre a 90°, e entrava na chapa ou ficava solto dela. Agora sai do canto real,
  com uma perna em cada face, e a ponta da peça inclinada acaba rente à chapa. No lado aberto (90° a 120°) a garganta da conta caiu para perna · cos(ψ/2): 5 % menos com a viga a 10 %, 22 % menos na mísula.
- Pedido do Eng. Rodrigo (25/12, 19h23 BRT), símbolo de furo por diâmetro com legenda: seguido o quadro «Simbologia das Furações» das pranchas de fabricação do escritório, em `estructo/desenho/furos_metalica.py`, o ponto único para o
  detalhe da ligação e as pranchas de fabricação. Furo maior que ø28,5 fica aberto, com o diâmetro ao lado, como nas pranchas.
