## 29/11/2026 — T.5N2d: vigas importadas do Guilherme-Anna conferem com a tabela do TQS

Pedido (coordenador, 29/11/2026): zerar as 13 posições travadas que sobraram no T.7 (#805) nas vigas do 02-TERREO.

Causas achadas e corrigidas:
- **Marcas trocadas** (V202, V204, V216, V219): a viga que recebe outra passava pela suspensão (`armacao.suspender`),
  que acrescenta peças e renumera tudo pela ordem do Estructo. A armação importada leva `origem = "TQS"` e a suspensão
  não mexe nela (aviso «suspensão: a do desenho do TQS»).
- **Posições faltando** (V202 N9, V204 N9, V215 N11, V216 N11, V219 N11): grampo no fim da viga tem −1 em 0x178; o
  leitor só aceitava +1. Agora o sinal é o sentido do grampo e o C = 2·⌈reto⌉ + dobra bate com a tabela (166, 136, 100).
- **Estribos de dois aços** (V204, V215) e barra ø5 de CA-60 (V207): `ArmacaoViga.acos` (N → aço) pela tabela do TQS
  («60B» = 60A, D-791); o Detalhar não cai mais.
- **V212**: estribo de 4 ramos (0x11C, D-1011), 56 peças C=121 como a tabela.
- **V202 N4**: 2ª dobra de 15 na ponta (0xB4, D-1012), C=110; desenhada no detalhe.
- **V207 N3**: faixa da direita para a esquerda dava 0 estribos.
- **V201, V207, V211, V213, V214, V220** (12 cm): o Estructo não dimensiona na torção (17.5.1.4.1); com a armadura do
  TQS saem com o detalhe dele e aviso (D-1013).
- **Balanço no começo** (V201, V202, V203, V209, V212, V217): x = 0 do desenho na ponta livre (D-1014); antes as
  barras da V202 passavam 1,6 m da ponta.

Resultado no Guilherme-Anna (cópia da nuvem): 20 de 20 vigas com desenho detalhadas e levadas ao editor, 132 posições,
nenhuma travada (antes 12 vigas e 13 travadas). Capturas fora do repositório (edifício do escritório), em
`estructo/importar-tqs/t5n2d/` da pasta do projeto.

Testes: `tests/test_tqs_vigas_t5n2d.py` (9; oráculo: a tabela de ferros do TQS e as contas à mão no cabeçalho).

Revisor independente: 3 rodadas, todas na D-1013 (o cálculo sem a torção não pode aparecer como válido): o erro vai
à Central, ao relatório global, à tabela de resultados e à comparação com o TQS (`VigaProcessada.calculada`); o editor
não recebe exigências; «Verificar furo» não responde. A 3ª rodada apontou só o «Verificar furo», corrigido. As flechas
da viga seguem calculadas com a armadura do TQS (não dependem da torção) e não vão à Central.

Pendências:
- 13 vigas com barras 2 a 6 cm além da ponta direita da viga do Estructo (viga do LDF mais curta; T.4e).
- D-1011 a D-1014 a conferir no G11T; D-1013 espera a escolha do Eng. Rodrigo.

## 29/11/2026 — T.5N2d, revisão visual do Eng. Rodrigo (13h Cuiabá)

- «Os grampos do lado direito da viga estão invertidos»: o grampo do fim (sentido −1 no 0x178) saía com s1 < s0 e o
  desenho punha a curva no vão. Agora s0 < s1, com a curva em s1 = x do TQS, na ponta da viga (V202 N9, V204 N9, V215,
  V216 e V219 N11).
- «Os ferros da armadura longitudinal estão ultrapassando o gabarito da viga»: duas causas.
  1. A viga do Estructo parava no EIXO da viga que está na ponta sem ser apoio (canto em L, viga que nasce na ponta do
     balanço); o TQS desenha até a face de fora dela. Novo `VigaEntrada.pontas` (`entrada.pontas_nas_vigas`), vale para
     toda viga do modelo, não só a importada: V201, V202, V203, V212, V217 (começo) e V204, V207, V213, V215, V216, V219,
     V220 (fim) ganham 6 cm (b/2 da viga da ponta); V209 22,5 cm.
  2. O x = 0 do desenho do TQS nem sempre é o eixo do primeiro apoio (V207: face de fora do P14). Agora a origem sai das
     faces dos apoios (linhas verticais da elevação, guardadas em `armadura_tqs["faces"]`), com a regra antiga para
     vigas importadas antes disto. Resultado no Guilherme-Anna: 0 barras além da viga (antes, 50 em 18 vigas).
- «A V201 deveria ter armadura de pele»: N7 e N8 ø8 3×2 entravam como barras de baixo. O DWG não tem campo para a pele;
  ela é o ferro reto «2x» desenhado no meio da altura da elevação (`armadura_vigas._na_alma`). V201, V203, V207, V213,
  V220, V901, V902 e V903 agora têm pele. (A V202 é 30/45, sem pele no TQS nem pela NBR 6118 17.3.5.2.3.)
- Testes: 2 novos em tests/test_tqs_vigas_t5n2d.py; o do grampo do fim corrigido (afirmava a convenção invertida).
  561 testes de vigas/planta/detalhe passando.
- Pendência: o N8 da V201 sai com C=859 e a tabela do TQS diz 858 (850,1 + 8 arredondado para cima).
- 2ª rodada (14h Cuiabá): o contorno da elevação agora acompanha a ponta nova (V207 passava 6 cm); a chamada do grampo
  dos positivos fica centrada no grampo, sem passar da curva; a fila dos positivos (`_Viga.y_inf`) desce abaixo do
  bloco dos grampos e das pernas das barras; a chamada da barra muito curta na ponta (U N6 da V204) vai para o lado do
  vão, fora das pernas. 775 testes de vigas/planta/detalhe/TQS passando.
- 3ª rodada (14h30 Cuiabá): a chamada da barra curta volta a ficar centrada embaixo dela (U de suspensão N6 da V204) e
  a fila de fora desce o bastante para a perna das barras dela não chegar à chamada da fila de dentro.
- 4ª rodada: a chamada do positivo mais curto que ela vai em duas linhas («2 N6 ø 12.5» / «C=95»); a fila de fora
  desce também para as pernas não chegarem à barra da fila de dentro (V202: U N4 × N5).
