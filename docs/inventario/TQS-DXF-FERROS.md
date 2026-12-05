# DXF de armadura do TQS (leitura de reserva, T.5/T.8)

Leitor: `estructo/tqs/dxf_ferros.py`; uso: `estructo/tqs/reserva_dxf.py`. Só leitura; o DXF nunca é gravado. O
DXF é a **reserva**: a armadura importada vem do DWG nativo com o Ferro Inteligente (`TQS-DWG-FERROS.md`, T.5N) e o
DXF só é lido para o elemento que ficou sem DWG (projeto recebido só em DXF, prancha exportada).

Formato estudado em 05/12/2026 em arquivos que não vão ao repositório (privado/): a prancha 003 de fundações do
edifício de conferência (Guilherme-Anna, V22), as pranchas de armação do escritório (004 a 008 de fundações, 011 de
pilares, 028 de vigas) e os DXFs de exemplo dos manuais do TQS (Fun_4_4). Os testes usam DXFs montados no próprio
teste (`tests/test_tqs_dxf_ferros_t5.py`).

## Perfis de camada

| Perfil | Quando | Textos | Título | Barras |
|---|---|---|---|---|
| `escritorio` | prancha com as camadas do `LAYERST.DAT` de armaduras (TEXTARM, TITULOS...) | TEXTARM | TITULOS | FERRO, FERROLONG ou outra (a prancha 003 exportada tem as barras na camada `17`) |
| `tqs` | desenho de elemento do TQS (camadas VIGAS/COTAS, níveis 200–255) | VIGAS (nível 1) | 222 | as camadas que não estão na lista de «não barra» |

A camada não decide o que é barra: o leitor tira da busca as camadas de cota, texto, título e hachura e liga a barra
pela geometria e pelas medidas (abaixo). A camada só leva o desenho de reserva aos níveis do Estructo
(`dxf_ferros.NIVEL_DA_CAMADA`; a camada da barra ligada vai ao nível 220 «Ferros», que sai em FERRO, azul).

## O que se lê

- **Título do elemento** (`S1`, `V3`, `P39 Lances 1 - 5`, `B10=B4=B21`, `B8+B9`): na camada de título; sem ela, o
  maior texto com nome de elemento. «=» separa elementos iguais; «+» junta os nomes de um elemento só (bloco com dois
  nomes). Cada entidade é do título mais próximo acima e à esquerda dela (até 3 alturas do título à direita: a cota
  da altura da sapata começa antes do título).
- **Escala**: «(ESCALA 1:25)» abaixo do título; a escala do desenho (cm do objeto por unidade do arquivo) sai das
  barras ligadas: 25 na prancha a 1:25 desenhada em cm de papel, 1 no desenho de elemento em cm reais.
- **Chamada**: TEXTs soltos na mesma linha de base e rotação: `qtd N<k> ø <bitola> [C/<esp>] C=<comp>`; o `ø` é
  `%%c`, no mesmo TEXT do número ou em outro; `C=VAR` na barra variável; o `C=` pode estar sozinho na linha de baixo
  (V133 da prancha 028). A etiqueta curta da faixa (`9 N2 C/11`) só confirma a quantidade e o espaçamento. A mesma
  posição chamada em várias faixas (estribos de cada trecho da viga) soma as quantidades.
- **Barra rebatida**: polilinha ou LINEs encadeadas perto da chamada (até 12 alturas do texto), com a medida de cada
  trecho escrita ao lado (até 3 alturas do meio do trecho); liga quando todos os trechos têm medida na mesma razão
  medida/comprimento e a soma dá o `C=` (± 1 cm por trecho, o arredondamento do TQS). O maior trecho é o reto; os
  outros, as dobras do início e do fim; a barra é de baixo quando as dobras vão para o lado de cima da chamada.
- **Tabela de ferros desenhada**: cabeçalho `AÇO POS BIT QUANT COMPRIMENTO` (`UNIT TOTAL` na linha de baixo), o
  título do elemento na primeira coluna, linhas de 6 valores (aço como `50A`, `60B`), até `RESUMO DE AÇO`. A tabela
  do grupo de iguais soma os elementos (`B3=B17+BE54=B19`: 3 blocos, N1 de 30 barras sai 90).

## Conferência e confiança

Cada posição é conferida com a linha da tabela do mesmo elemento (quantidade × iguais, ø, C ± 1 cm). Confiança
**alta**: confere e a barra rebatida está ligada; **média**: confere sem barra ligada (estribo, cujo C= tem os ganchos
e não é a soma das medidas); **baixa**: alguma pendência. O elemento está **conferido** quando há tabela, nenhuma
pendência e nenhuma posição baixa; **barras ligadas** quando, além disso, toda posição é alta.

Resultados (05/12/2026): Guilherme-Anna prancha 003, 20/20 posições das 10 sapatas iguais às do DWG nativo e da
`_TB.LST`; escritório, sapatas 14/14 conferidas, blocos de 23 a 37 por prancha conferidos, vigas 13/15; pilares não
conferem (estribos chamados por lance, a ler numa fatia própria); lajes fora desta fatia.

## O que a reserva faz

- sapata com as barras ligadas e as duas malhas de baixo: `armadura_tqs` no formato do DWG nativo (`leitor: "dxf"`),
  detalhada como a do DWG;
- o resto: `desenho_tqs` (o desenho do elemento em `DocumentoDesenho`, as posições lidas, a tabela, as pendências); o
  Detalhar põe o desenho no lugar do detalhe calculado; relação e resumo de aço pela tabela do DXF; aviso TQS-DXF na
  Central; «TQS › Promover a ferros» relê o DXF corrigido. Hipóteses na D-1016.
