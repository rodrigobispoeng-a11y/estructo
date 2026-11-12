# Referência de detalhamento: o padrão do SapataCalc

Levantamento para o P.6a (aplicação de sapata no editor gráfico, ADR-0007) e para a frente de blocos
(Fase Q), que usa este mesmo documento. Fonte: repositório `SapCalc` (somente leitura), commit
`f6ddaf0`, módulos `sapcalc/armacao.py` (modelo das posições, tabela e desenho) e `sapcalc/cad.py`
(camadas, folha e DXF). Nada do código do SapataCalc foi copiado para cá; o texto descreve o padrão.

**Situação: AGUARDA VALIDAÇÃO.** As seções 9 e 10 (o que o Estructo segue e as tolerâncias de
comparação) precisam do aceite do Eng. Rodrigo antes do primeiro caso comparativo do P.6a
(CLAUDE.md: tolerâncias aprovadas antes). As escolhas de formato estão na D-149.

## 1. Unidades, escala e altura de texto

- Desenho modelado em **cm**, DXF **R2010** com `$INSUNITS = 5` (centímetros).
- Escala: **1:25** quando o maior lado da sapata é até 2,00 m, **1:50** acima (pedido do usuário de
  01/11/2026). No lote (várias sapatas num DXF), uma escala só: 1:25 se todas têm até 8 m de lado.
- Altura de texto `t = 0,2 · escala` cm, isto é, **2 mm no papel** (5 cm em 1:25, 10 cm em 1:50).
  Todas as distâncias do arranjo são múltiplos de `t`.
- Fonte: estilo de texto próprio (`SAP`) com **Arial** (`arial.ttf`); as larguras de texto da tabela
  são medidas com as métricas da Arial.
- Estilo de cota próprio: texto `t`, seta tipo *architectural tick* de `0,4 t`, separador decimal
  vírgula, uma casa e sem zeros à direita.

## 2. Camadas

| Camada | Cor ACI | Conteúdo |
|---|---|---|
| `SAP-FORMA` | 7 | contorno da sapata e do colarinho |
| `SAP-PILAR` | 1 | pilares em planta e corte |
| `SAP-ARMADURA` | 5 | malha inferior, estribos |
| `SAP-ARMADURA-SUP` | 6 | malha superior |
| `SAP-COTAS` | 3 | cotas |
| `SAP-TEXTOS` | 2 | chamadas, títulos, notas, linhas de distribuição |
| `SAP-TABELA` | 2 | tabela e resumo de aço |
| `SAP-OCULTAS` | 8 | linhas ocultas (tipo `DASHED`, escala do tipo de linha por trecho) |
| `SAP-CORTES` | 150 | marcas de corte |
| `SAP-MAGRO` | 8 | lastro de concreto magro (contorno e hachura) |
| `SAP-ALERTA` | 1 | tarja «VERIFICAR DIMENSIONAMENTO!» sobre a tabela quando há pendência grave |

## 3. Arranjo da folha (uma sapata)

1. Em cima, à esquerda: nome da sapata em `2,4 t` e, abaixo, `(ESCALA 1:25)` em `t`.
2. **Planta** com as malhas, as linhas de distribuição e as marcas dos cortes fora da planta.
3. À direita da planta: **CORTE B-B** (direção y) girado 90°, base à direita; depois, os croquis das
   posições paralelas a y, também girados (superior, depois inferior).
4. Abaixo da planta: **CORTE A-A** (direção x); abaixo dele, os croquis das posições paralelas a x
   (superior, depois inferior); por último, os croquis dos estribos lado a lado.
5. À direita do corte A-A, abaixo da linha da planta: **tabela de aço** e, abaixo, **NOTAS:**.
6. Vão entre blocos de `4 t`. No lote, os desenhos vão numa grade sem a tabela e a tabela
   consolidada fica à direita da grade, afastada de `10 t`.

## 4. Barras e chamadas

- Barra da sapata em **U**: trecho reto e duas pernas, todas as medidas **externas**. Cada trecho é
  arredondado **para cima em cm inteiros**. Comprimento `C` = soma dos trechos, **sem** correção
  de dobra.
- Chamada completa (no croqui): `23 N1 φ 12,5 C/13 C=290`. Quantidade, marca, bitola com vírgula
  decimal, espaçamento, comprimento em cm inteiros.
- Chamada curta (na linha de distribuição da planta): `23 N1 C/13`.
- Espaçamento escrito: o do dimensionamento pela quantidade, `(vão − 2c − ø)/(n − 1)`, **para baixo
  em 0,5 cm** (`9,52 → 9,5`; `9,07 → 9`).
- No DXF, `φ` e `Ø` viram `%%c`: o símbolo que o CAD mostra é o de diâmetro.
- Croqui: medida do trecho reto por dentro do U, de cada perna ao lado, chamada completa embaixo
  (em cima na malha superior). Aço CA-25 sem gancho ganha a nota da ponta (gancho semicircular a
  detalhar).
- Estribo (punção/cortante): retângulo `b × h` externo com ganchos a 135° num canto, a medida de
  cada lado e duas linhas embaixo: a chamada e `ganchos 135° de <g> cm`. Altura variável vira
  `h1 a h2`.

## 5. Linha de distribuição

Fora da sapata, no eixo das barras: linha da primeira à última barra, com setas e traços nas pontas.
A barra representativa chega à linha com um ponto cheio de raio `0,15 t`. A chamada curta fica do
lado de fora, girada 90° nas barras paralelas a x.

## 6. Tabela de aço

- Canto superior esquerdo na origem do bloco. Cabeçalho em **três linhas**: nomes (`AÇO`, `POS`,
  `BIT`, `QUANT`, `COMPRIMENTO` sobre as duas últimas), `UNIT` / `TOTAL`, e as unidades (`mm`,
  `cm`) em `0,8 t`.
- Um **grupo por sapata**: linha com o nome e, abaixo, as posições. Colunas
  `AÇO | POS | BIT | QUANT | UNIT | TOTAL`, valores alinhados à direita, `POS` sem o `N`.
- Larguras pelas larguras dos textos (Arial) mais folga de `1,4 t`. Altura de linha `1,7 t`.
- **RESUMO DE AÇO** abaixo, afastado `2,5 t`: `AÇO | BIT (mm) | COMPR (m) | PESO (kgf)`. Por aço e
  bitola: `COMPR = Σ QUANT · UNIT`, `PESO = COMPR × massa linear nominal` (7850 kg/m³,
  `π ø² / 4`), os dois arredondados ao inteiro no fim.
- Fecha com uma linha por aço: `Peso Total 50A = 66 kgf`. O total de cada aço soma os pesos **sem
  arredondar** e arredonda no fim. **Sem perdas.**
- Nomes do aço: `25A`, `50A` e **`60B`** para CA-60.

## 7. Notas

`NOTAS:` e, em linhas de até 60 caracteres, com espaçamento de `1,6 t`:
cobrimento e «Medidas em cm.»; aço e fck; combinações da envoltória; lastro de concreto magro (5 cm
por padrão, só no desenho); «Arranques dos pilares não detalhados.»; e os avisos do detalhamento.

## 8. Diferenças para as convenções do Estructo

| Tema | SapataCalc | Estructo hoje | Onde está a regra do Estructo |
|---|---|---|---|
| Símbolo da bitola na tela | `φ` | `ø` | PADRAO-DESENHO-ARMACAO 4.2 |
| Separador decimal | vírgula (`12,5`) | ponto (`12.5`), como os DXF do TQS | PADRAO 4.2 |
| Fonte | Arial | Romans nos textos de ferro e tabelas; OpenGost nos demais | pedido de 12/11/2026, J.19 |
| Altura de texto | 2 mm em tudo | 2,0 mm corpo, 2,5 mm cabeçalho e títulos | PADRAO 4.1 e 7.1 |
| Comprimento da barra | soma dos trechos externos, sem correção | externas + `ø·tan(θ/2)` por dobra (padrão); `simples` e `eixo` disponíveis | D-139, `barra.py` |
| Perdas no resumo | nenhuma | 7,5 % por padrão, campo explícito | D-06 |
| Arredondamento | trechos para cima em cm; espaçamento para baixo em 0,5 cm | comprimento ao cm mais próximo; espaçamento nominal da faixa em cm | `relacao_ferros._cm` |
| Nome do CA-60 | `60B` | `60A` | PADRAO 7.1 |
| Camadas | `SAP-*` com cores próprias | níveis do documento, conversão pela tabela do escritório | D-136, D-148 |
| Tabela | um grupo por elemento com linha de título; cabeçalho de 3 linhas | uma tabela por objeto, cabeçalho de 1 linha, filtro por elemento | P.3g |

## 9. Proposta: o que o P.6a segue

Recomendação, para aceite:

1. **Conteúdo e quantidades iguais aos do SapataCalc**: mesmas posições, marcas, quantidades,
   bitolas, trechos e espaçamentos, os mesmos cortes (planta, A-A, B-B, croquis, estribos), a mesma
   tabela e as mesmas notas. A aplicação de sapata usa a convenção de comprimento `simples` (soma
   dos trechos externos, já no `barra.py`) e os arredondamentos do app (trecho para cima em cm,
   espaçamento para baixo em 0,5 cm), para que os números batam um a um.
2. **Formato pelo padrão do Estructo** (Romans, alturas do PADRAO, níveis do documento), com uma
   opção «formato da família» na aplicação que liga vírgula decimal, `φ`, cabeçalho de 3 linhas e
   perdas zero, para quem quiser a prancha idêntica à do app.
3. Perdas: a aplicação de sapata abre com **0 %**, como o app; o campo continua visível no resumo.

## 10. Proposta de tolerâncias da comparação (P.6a)

Comparação do DXF do Estructo com o DXF do SapataCalc para os mesmos dados sintéticos, item a item:

| Grandeza | Tolerância proposta |
|---|---|
| Número de posições, marcas, quantidades, bitolas, aço | exata |
| Trechos e comprimento `C` de cada posição (cm) | exata, na convenção `simples` |
| Espaçamento escrito (cm) | exato |
| Coordenada de cada barra na planta e no corte | ±0,1 cm |
| Comprimento total por posição (cm) | exato |
| COMPR por bitola no resumo (m, inteiro) | exato |
| PESO por bitola e Peso Total por aço (kgf, inteiro), perdas 0 % | exato |
| Contorno da forma, pilares, magro e cotas (valor da cota) | ±0,1 cm |
| Vistas presentes (planta, A-A, B-B, croquis, estribos, tabela, notas) | todas |
| Texto das notas | mesmo conteúdo; quebra de linha livre |
| Posição dos blocos na folha, larguras da tabela, fonte, camada | não comparados (formato do Estructo) |

Diferença fora da tolerância é defeito do Estructo ou divergência registrada no DUVIDAS, nunca
ajuste do oráculo.
