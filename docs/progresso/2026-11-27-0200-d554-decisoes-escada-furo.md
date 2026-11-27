## 27/11/2026 — D-554: decisões do Eng. Rodrigo (escadas e furo da viga)

Thread «Detalhe de armadura em 3D». Respostas do Eng. Rodrigo de 26/11 às 21h41 (Cuiabá) aos itens abertos da D-554.

O que mudou (2D e 3D):
- Item 7, escada lisa e vigas inclinadas: os ganchos do reforço (N5) têm hk − (Ø1 + Ør)/2 e terminam na altura da
  perna da principal; a ponta deixou de ficar a 1,3 cm da face. A chamada da rotina (C) não muda.
- Item 12, escada em balanço: a negativa do degrau corre abaixo das barras de cima da viga (reforço + 1 mm) e desce a
  perna no meio da viga, entre as barras dos dois lados, até o ramo de baixo do estribo; no 3D anda em s para não cair
  em cima da perna de um estribo. O balanço do caso padrão ficou sem conflito (eram 15 C1).
- Item 13, espinha com degrau maciço: distribuição do degrau só fora da largura da viga, `ys_distribuicao` comum ao 2D
  e ao 3D (4 por degrau no caso padrão, eram 5).
- Item 20, furo: com mais de 4 barras numa camada do banzo (`max_barras_banzo_furo`), a bitola sobe até caber; o caso
  do teste passa de 5 ø8 a 3 ø10 (C = 106) e o C4 sai.

Testes (oráculos à mão no próprio teste; os oráculos antigos mudaram por decisão do Eng. Rodrigo, registrada na D-554):
test_escada_rotina_d541 (novo teste do gancho do reforço), test_armadura_3d_escada (balanço e degrau maciço),
test_escada_viga_d543, test_vigas_v6c4b2_furos_pecas, test_armadura_3d_viga_complementos.

Pendências: espinha com degrau maciço, último estribo com a chegada na quebra do topo (C1), fora da decisão do item 13;
item 14 (1º estribo da espinha com viga sob o 1º degrau) sem resposta.

## 27/11/2026 — estribos em toda a viga inclinada (pedido do Eng. Rodrigo)

- `escada_viga.estribos_da_viga`: estribos fechados também nos patamares (verticais), inclinados no lance; cada um cabe
  na faixa da viga com cobrimento, fica fora dos apoios e desvia de ganchos e dobras. Espinha padrão: 9 + 21 + 4 = 34.
- 3D (`colocacao`) e 2D (`escada_viga_desenho`, uma faixa por trecho) usam a mesma lista.
- Achado marginal: balanço com ai = as = 2, C1 N3 × N4 tangente por 0,1 mm num canto (a tratar).
- Próximo: dimensionar a viga inclinada (flexão, cortante, torção, pele), hipóteses em D-575.
