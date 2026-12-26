## 16/12/2026 — VE.8b: cena física do visualizador de esforços só quando o Modelo 3D pede (aprovado 16/12)

Pedido do Eng. Rodrigo (16/12, 12h53 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Achado: o 1º quadro do visualizador esperava a cena física do edifício inteiro (sólidos, enchimentos e recorte dos
encontros: ~5 s no pórtico da OBRA-7), mesmo com o «Modelo 3D» desligado: `_enquadrar_barras` pede o quadro completo,
que espera a montagem noutra linha (MS.4). E, quando ela chegava, a vista reenquadrava pela caixa da cena física
(estacas até −40 m): na 1ª abertura do pórtico o topo do edifício ficava cortado e o enquadramento era diferente do de
voltar ao pórtico pela troca de modelo (que é o das barras, `_enquadrar_barras`, como o código pretende desde o PV.1).

O que mudou:
- `Cena3D.carga_sob_demanda`: com a montagem noutra linha, ela só começa quando pedida (e o relógio de malhas da vista
  não fica girando enquanto isso).
- Visualizador: abre com a cena física por montar; o «Modelo 3D» e a medição pedem (`VistaEsforcos.pedir_solidos`);
  o quadro não espera a montagem que ninguém pediu e a cena que chega não mexe na câmera.

Medida (nuvem, OpenGL por software; OBRA-7 com os resultados guardados; base = VE.8a):

| | antes | depois |
|---|---|---|
| Abrir o pórtico até o 1º quadro | 7,7 s | 3,4 s |
| Ligar o Modelo 3D (tela travada) | 2,4 s | 0,2 s, os sólidos chegam ~6 s depois (um quadro de 2,3 s na chegada) |

Imagem: a 1ª abertura passa a ser idêntica, pixel a pixel, à de voltar ao pórtico na base (0 pixels diferentes).
Testes: `test_cena_fisica_so_quando_o_modelo_3d_pede`, `test_montagem_sob_demanda_so_comeca_quando_pedida`.

Enquadramento aprovado pelo Eng. Rodrigo (16/12, «Enquadrar pelas barras»).

Pendente: o quadro de 2,3 s quando a cena física chega (aplicar o recorte e os lotes na
linha da tela); a coleta de lixo depois de abrir; VE.9.
