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
