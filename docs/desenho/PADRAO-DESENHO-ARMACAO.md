# Padrão de desenho de armação do Estructo

**Versão 0.1 • 05/11/2026 • Especificação (nada implementado)**

Este documento fixa como o Estructo vai desenhar armaduras: camadas, textos, cotas, símbolos, escalas,
tabelas e organização de prancha. A referência principal são DXFs de exemplo do TQS V22 que o
Eng. Rodrigo separou em 05/11/2026. O que vale aqui é a **convenção de desenho** (prática brasileira
de detalhamento que o escritório já usa e que o TQS segue), não a cópia do TQS: os símbolos, blocos,
fontes e carimbo do Estructo são próprios, e só a saída DWG/DXF fala a "língua de camadas" do TQS,
para o escritório continuar usando a tabela `LAYERST.DAT`.

Ligações: PLANEJAMENTO 11 (armaduras), 13.3 a 13.6 (cotas, pranchas, emissão), D.2 do ROADMAP
(tabelas de camadas), gates G10A e G11A.

## 1. Material estudado

- Origem: `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\Estructo_v0.1\REF-TQS\DXF EXEMPLOS` (79 arquivos `.DXF`).
- **Os DXFs não vão para este repositório.** São saídas do TQS (regra do CLAUDE.md) e o desenho de
  plotagem traz número de obra, código de desenho e data. Se for preciso usá-los em teste, vão para o
  repositório privado `estructo-baselines`; aqui só entram arquivos sintéticos no mesmo formato.
- Estudados a fundo (38): vigas (V_7_4, A_9_13), pilares (P_8_5), lajes positiva e negativa
  (L_3_14, L_3_15), cisalhamento de laje (L_3_4), sapata (Fun_4_3), bloco sobre estacas (Fun_4_4),
  escada (E_22_2), reservatório (EE_25_1), pré-moldado (PR_24_4), detalhe sem tabela (A_9_4),
  biblioteca de tipos de ferro (A_9_2), lista de ferros desenhada (A_9_3), tabela de ferros (G_1_3),
  moldura e carimbo (G_1_2), prancha montada (G_1_6, G_1_7), telas soldadas (A_9_7 a A_9_16),
  protensão (L_3_7 a L_3_9) e plantas de formas e locação (F_2_*, P_8_2) para comparação.
- Fora do escopo deste documento (tratados quando o tema entrar no roadmap): alvenaria estrutural
  (Alv_*), paredes de concreto (Par_*), SISEs, treliçadas, grelha e pórtico.

## 2. Formato dos arquivos

| Item | Observado | Decisão para o Estructo |
|---|---|---|
| Versão DXF | Cabeçalho `AC1002`, conteúdo de R12 (POLYLINE/VERTEX, sem LWPOLYLINE, sem MTEXT, sem DIMENSION) | Exportar DXF R2018 por padrão (ezdxf) e oferecer R12 "compatível TQS". Os testes de importação aceitam R12 |
| Unidade do desenho de elemento | Centímetro, em verdadeira grandeza | Interno em mm (ADR-0001); exportação em cm por padrão, configurável |
| Escala | Em `$LTSCALE` (50 vigas/lajes, 25 sapatas/blocos/escadas/pré-moldados, 20 pilares) | A escala é propriedade da vista; textos e símbolos são dimensionados em mm de papel × escala |
| Unidade da prancha | Centímetro de papel em 1:1 (prancha A1 = 84,1 × 59,4) | Folha em mm de papel; exportação da folha em cm ou mm, configurável |
| Cotas | Desenhadas com LINE + TEXT + CIRCLE (marcador), nunca DIMENSION | Cota é objeto do Estructo; na exportação, opção "cota explodida" (como o TQS) ou DIMENSION associativa |
| Textos | Um TEXT por campo, alinhado à esquerda, fator de largura 1, estilo STANDARD (`ROMANS.SHX`) | Fonte própria monoespaçada de traço simples na tela/PDF; na exportação, estilo mapeável (padrão `ROMANS.SHX`) |
| Diâmetro | Código `%%c` (ø) seguido de espaço e bitola em mm com ponto decimal: `%%c 6.3`, `%%c 12.5` | Igual na exportação; na tela e no PDF, glifo ø |

## 3. Camadas

### 3.1 Dois sistemas de numeração

Os DXFs mostram **duas numerações diferentes** de camadas, e isso explica por que os números do
`LAYERST.DAT` de armaduras não aparecem nos desenhos de elemento:

1. **Desenho de elemento** (vigas, pilares, lajes...): níveis TQS 200 a 255, mais alguns nomeados
   pela tabela de formas (o DXF sai com a tabela de camadas de formas aplicada, por isso o nível 1
   aparece com o nome `VIGAS` e o 221 com o nome `COTAS`, mesmo num desenho de armadura).
2. **Prancha de plotagem** (G_1_6): o TQS remapeia os níveis para 1 a 14. Esses são os números do
   `LAYERST-armaduras.DAT` (`INDICACAO`=1, `TEXTARM`=2, `LINHACOTA`=3, `FERROLONG`=4,
   `TITCORTE`=5, `FERRO`=6, `TITULOS`=7, `BLOCOEPS`=8, `LINHAS`=9, `HACHURA`=14).

Conclusão: a tabela de conversão do escritório se aplica **à prancha**, não ao desenho de elemento.
O conteúdo confere em parte (nível 2 = textos de posição, 5 = títulos de corte e nomes de apoio,
7 = título do desenho, 1 = setas e marcadores preenchidos), mas a regra exata de remapeamento
2xx → 1..14 não foi encontrada nos arquivos. Ver DUVIDAS D-05.

**Decisão do Eng. Rodrigo (08/11/2026, D-05):** o Estructo não reproduz esse remapeamento. Cada
categoria de elemento, na planta de fôrmas e nos detalhes de armadura, tem um nível pré-definido
(como no TQS). Na geração da planta e na emissão em PDF e DXF, um único arquivo de configuração
converte o nível na cor ou pena impressa e na camada do DXF. Os números de níveis observados acima
servem de ponto de partida para os níveis padrão.

**Confirmação pela instalação do TQS (05/11/2026, `docs/inventario/TQSW.md` 2.4):** o arquivo de
critérios de desenho de armação fixa 220 = linhas de ferro, 221 = cotagem, 222 = título,
202 = multiplicador, 223 = tabela de ferros variáveis, 224 = ferros em corte, 226 = corte,
217 = círculo da posição, 219 = tabela de quantitativos; texto de ferros 0,20 cm de papel. As
leituras da tabela 3.2 para esses níveis ficam confirmadas.

### 3.2 Categorias semânticas do Estructo

Cada entidade da cena de armação tem uma categoria. A categoria é a fonte da verdade; o nível TQS e
a camada final saem de tabelas, por tipo de desenho (PLANEJAMENTO 13.5).

| Categoria Estructo | Conteúdo | Nível TQS no desenho de elemento (observado) | Cor/linha observadas |
|---|---|---|---|
| `arm.barra.posicao` | Barra no lugar, dentro da forma (elevação, estribo na seção) | 239 | 6, contínua |
| `arm.barra.rebatida` | Barra desenhada à parte com as medidas dos trechos | 220 | 4, contínua |
| `arm.barra.corte` | Barra cortada na seção (círculo ou símbolo) | 224 (blocos) e 226 (círculos) | 1 e 7 |
| `arm.texto.posicao` | Chamada da barra: quantidade, marca, ø, espaçamento, comprimento e medidas dos trechos | 1 (nome `VIGAS` herdado) | 7 |
| `arm.cota` | Cotas, linhas de chamada, faixas de distribuição e seus textos | 221 (`COTAS`) | 130 |
| `arm.cota.auxiliar` | Linhas de extensão e de cota soltas | 216 | 88 |
| `arm.forma` | Contorno do concreto em elevação, nomes de seção (`20/45`) | 253 | 7 |
| `arm.forma.secao` | Contorno do concreto na seção transversal | 225 | 9 |
| `arm.apoio` | Pilares e vigas de apoio cortados, nomes de apoio | 253, 254, `PILVAR` | 7, 9, 13 |
| `arm.eixo` | Eixos de pilar e de estaca | 214 | 12, traço-ponto |
| `arm.projecao` | Linhas de projeção e chamada pontilhadas | 210 | 7, pontilhada |
| `arm.oculta` | Faces ocultas (laje, viga invertida) | 211 | 5, tracejada |
| `arm.titulo` | Título do desenho (`V3`, `P5 Lance 1`, `Cobertura - Armadura positiva`) | 222 | 1 |
| `arm.titulo.corte` | Indicação e título de corte (`A`, `Corte A`, `Det. F1`) | 226, 247, 254 | 7, 3, 9 |
| `arm.multiplicador` | Número de repetições (`1X`, `10x`) | 202 | 1 |
| `arm.nivel` | Nomes e marcas de nível (`Tipo`, `Fundacao`) | 213 | 5 |
| `arm.metadado` | Texto oculto com a geometria do elemento (`$DIMS ...`) | 212 | -88 (desligada) |
| `arm.tela` | Telas soldadas: contorno, designação e relação | 226, 228, 231, 232, 233 | vários |
| `arm.protensao` | Cabos, ancoragens, perfis | 233, 236 | 5 |
| `arm.direcao` | Direção principal da laje | 248 (`_DIRPRI`), `DIRLAJE` | 11 |

As cores e os níveis da tabela acima são **observações** (o que o exemplo trouxe), não regra
normativa. A tabela de níveis TQS fica em arquivo de configuração do Estructo, editável, com estes
valores como padrão.

### 3.3 Tipos de linha

Quatro tipos além da contínua, com padrão em unidades de papel × `$LTSCALE`:

| Nome observado | Desenho | Uso |
|---|---|---|
| `ESTILO_TQS_0001` | tracejada (traço 1,0, espaço 0,3) | ocultas, estacas sob o bloco |
| `ESTILO_TQS_0002` | pontilhada (0,4 / 0,3) | projeção, linhas de chamada |
| `ESTILO_TQS_0003` | traço-ponto | eixos |
| `ESTILO_TQS_0004` | traço-dois-pontos | eixos de planta (formas) |

O Estructo usa nomes próprios (`EST_TRACEJADA`, `EST_PONTILHADA`, `EST_EIXO`, `EST_EIXO2`) e mapeia
para esses na exportação "compatível TQS".

## 4. Textos

### 4.1 Alturas (em papel)

Altura no desenho ÷ escala dá o tamanho no papel. O padrão observado é muito estável:

| Uso | Papel | Exemplos (altura no desenho / escala) |
|---|---|---|
| Chamada de barra, cotas, textos correntes | **2,0 mm** | 10/50, 5/25, 4/20; na prancha, 0,20 cm |
| Faixa de distribuição de estribos | 1,7 mm | 8,5/50 |
| Texto de barras na seção (`3 ø10`) | 1,5 a 1,8 mm | 7,5/50, 9/50 |
| Nomes de apoio (`P4`), cabeçalho de tabela | 2,5 mm | 12,5/50; 0,25 cm |
| Título de corte (`Corte A`, `Det. F1`) | 3,4 mm | 17/50 |
| Título do desenho | 4 a 8 mm | 8/20, 10/25, 34/50 (6,8), 40/50 (lajes) |
| Multiplicador `1X` | 4 mm | 20/50 |
| Número da prancha no carimbo | 8 mm | 0,8 cm |

Padrão do Estructo: tabela de estilos de texto em mm de papel com esses valores, editável no
template do escritório. A altura nunca é digitada em unidade de desenho.

### 4.2 Chamada de barra

A chamada é uma linha com campos em ordem fixa, cada campo um TEXT separado e espaçado de duas
alturas de texto:

```
<quantidade>  N<marca>  ø <bitola>  [C/<espaçamento>]  C=<comprimento>  [(inf)|(sup)]
2  N3  ø 10  C=424
19  N1  ø 6.3  C/20  C=220
3x2  N1  ø 12.5  C/5  C=826        (quantidade como produto: 3 grupos × 2)
8  N5  ø 8  C/20  C=567            (girada no ângulo da barra, ex. lance de escada a 331°)
```

- Comprimento total `C=` em cm inteiros. Bitola em mm, ponto decimal.
- As medidas de cada trecho da barra rebatida ficam junto do trecho: paralelas ao trecho horizontal
  e giradas 90° nos trechos verticais e ganchos (`15` / `409` / `15`). Dobras inclinadas levam o texto
  no ângulo do trecho (346°, 293° observados).
- Em lajes, a faixa coberta pela distribuição aparece entre parênteses na linha de cota:
  `(380)`, `(180)`.
- Telas soldadas: `N35 - Q335 - 2.45 x 6.00` (marca, designação, dimensões em m).
- Barras na seção: `3 ø10` ao lado do grupo; estribos na faixa: `9  N5  ø 5  C/18` sobre a linha da
  faixa.

No Estructo a chamada é **uma etiqueta** ligada à barra (PLANEJAMENTO 13.3), com esses campos; a
exportação "explode" em TEXTs separados quando o perfil for "compatível TQS".

## 5. Cotas e símbolos

- **Cota**: linha de cota, linhas de extensão e marcador circular pequeno nas pontas (círculo de raio
  ~0,2 mm de papel), texto acima da linha, centrado. Sem setas.
- **Faixa de distribuição**: linha com marcadores nas pontas, texto da distribuição acima.
- **Barra em corte**: círculo (bloco de raio unitário escalado pela bitola). No pilar há variantes
  para barra que **passa**, **morre**, **engasta** (arranque) e **outra** (blocos `FERPAS`, `FERMOR`,
  `FERENG`, `FEROUT`, três tamanhos cada) e para **luva** superior e inferior.
- **Indicação de corte**: letra nas duas pontas da linha de corte, com seta; título `Corte A` sobre a
  vista. Escadas usam símbolo triangular com a letra (`_CORTEA`) e seta `Desce`.
- **Detalhe**: chamada `Ver Det. F1` no desenho principal e título `Det. F1` no detalhe.
- **Direção principal da laje**: seta dupla (`_DIRPRI`).
- **Nível**: triângulo com o nome do pavimento (`Tipo`, `Fundacao`) na elevação do pilar.

O Estructo desenha esses símbolos como **símbolos próprios** (biblioteca do Estructo), com o mesmo
significado. Na exportação "compatível TQS" os nomes de bloco podem ser mapeados por tabela.

## 6. O que cada desenho de elemento contém

| Elemento | Escala | Vistas |
|---|---|---|
| Viga | 1:50 | Título; elevação com contorno, apoios (pilares cortados com nome) e barras no lugar; barras longitudinais rebatidas abaixo, uma por posição, com chamada e medidas; faixa de estribos com quantidade e espaçamento; estribo rebatido; seções transversais com barras em corte e `n øφ` por camada; detalhes (`Det. F1`) |
| Pilar | **Referência: Eberick** (PLANEJAMENTO 13.5), não o TQS | O conteúdo e a composição do desenho de pilar seguem a referência do Eberick enviada pelo Eng. Rodrigo (reiterado em 05/11/2026). Do DXF do TQS (P_8_5) só se aproveita a linguagem gráfica comum: camadas, alturas de texto, formato da chamada de barra e os tipos de barra em corte (passa, morre, arranque, luva) como símbolos |
| Laje | 1:50 | Título `<pavimento> - Armadura positiva/negativa`; multiplicador `1X`; planta com contorno, pilares e vigas; cada posição desenhada uma vez, com faixa entre parênteses; negativas com comprimento para cada lado do apoio |
| Cisalhamento de laje | 1:50 | Planta com os grupos de estribos e chamadas por região |
| Sapata | 1:25 | Título; planta com as duas malhas e chamadas; corte com contorno, barras em corte e pilar; cotas de forma |
| Bloco sobre estacas | 1:25 | Título; planta com estacas (eixos e contorno), malhas e chamadas; dois cortes com estacas tracejadas, barras e pilar |
| Escada | 1:25 | Planta do lance com indicação de cortes e sentido; cortes com armadura inferior e superior (`(inf)`, `(sup)`), patamares |
| Reservatório e pré-moldado | 1:50 e 1:25 | Mesma linguagem das vigas e lajes, com quantidades em produto (`3x2`) |

Esses conteúdos completam os casos de aceite do PLANEJAMENTO 11.4 e 13.5. **Pilar é exceção:**
segue a referência do Eberick em tudo o que é conteúdo e arranjo (vistas, seção, elevações
ortogonais, formas das barras junto ao detalhe, 3D ao lado); deste documento só valem as camadas,
textos e símbolos.

## 7. Tabelas

### 7.1 Tabela de ferros (relação de aço)

Colunas, nesta ordem, agrupadas por elemento (`V1`, `V2`...):

| AÇO | POS | BIT (mm) | QUANT | COMPRIMENTO UNIT (cm) | COMPRIMENTO TOTAL (cm) |
|---|---|---|---|---|---|

- Aço como `50A` / `60A` (CA-50 / CA-60).
- Texto 2,0 mm, cabeçalho 2,5 mm, em unidade de papel.

### 7.2 Resumo de aço

| AÇO | BIT (mm) | COMPR (m) | PESO (kgf) |
|---|---|---|---|

Fecha com `Peso Total 50A = ... kgf` e `Peso Total 60A = ... kgf`. No exemplo os pesos batem com a
massa linear nominal sem acréscimo de perdas (ø5: 177 m → 27 kgf; ø10: 106 m → 66 kgf). O Estructo
usa a massa linear da NBR 7480 e mostra o critério de perdas como campo explícito, 7,5 % por padrão
(decisão de 08/11/2026, DUVIDAS D-06).

### 7.3 Lista de ferros desenhada

Variante com o desenho da barra na linha: `POS | DIAGRAMA | ø | Q | COMPRIMENTO UNIT | TOTAL |
OBSERVAÇÃO`, com o diagrama cotado por trecho e a observação `RD=<n>` no TQS. O Estructo não reproduz o `RD=`: o raio de dobra vem da NBR 6118 por
bitola e aço (decisão de 08/11/2026, DUVIDAS D-07). Dobras
desenhadas por blocos de gancho a 90°, 135° e 180°, esquerda e direita.

### 7.4 Biblioteca de tipos de barra

O TQS tem ~120 formas paramétricas (`T1` a `T121`): reta, L, U, estribos fechados e abertos, com
dobras a 45°, ganchos e trechos inclinados, cada uma com parâmetros `A` a `F`. O Estructo **não**
copia esse catálogo: a barra é uma curva paramétrica (PLANEJAMENTO 11.1) e a "forma" é um rótulo
derivado. Um catálogo de formas próprio, com parâmetros nomeados, serve para a lista desenhada e
para a importação de barras do TQS (G04T), onde se fará a correspondência forma TQS → curva.

### 7.5 Telas soldadas

`N.` (marca) | `Q.` | `DESIGNAÇÃO` (Q138, Q196, Q335...) | `DIM.` (m × m) | `Peso Unit. (kgf)`, mais
esquema de corte das telas e resumo. Entra quando lajes com tela entrarem no escopo.

## 8. Prancha

- Formato A1 (84,1 × 59,4 cm) no exemplo; formatos e margens pela NBR 10068 (PLANEJAMENTO 13.5).
- Moldura com margem e linha de corte.
- **Arranjo**: desenhos de elemento em linhas, da esquerda para a direita e de cima para baixo, cada
  um com seu título; **tabela de ferros e resumo de aço numa coluna no canto superior direito**;
  **carimbo no canto inferior direito**. A montagem automática do Estructo (PLANEJAMENTO 13.6) parte
  desse arranjo.
- **Carimbo por campos**: o modelo do carimbo usa variáveis substituídas na emissão. Observadas:
  cliente, obra (edifício), título em duas linhas, data, escala, nome da planta, número da prancha,
  número do projeto, revisão, fck, Ecs e tabela de revisões (data, autor, assunto para as revisões
  0, 1, 2...). O Estructo terá carimbo próprio, editável pelo escritório, com os mesmos campos lidos
  do cadastro do projeto (ENT-01) e da folha; folha multiescala não mostra escala global falsa.
- Código de desenho no exemplo do tipo `M_F-TIP-VIG-001-R00` (disciplina, pavimento, tipo, número,
  revisão). O Estructo deixa o padrão de nome configurável, com esse formato como sugestão.

## 9. Exportação "compatível TQS"

Perfil de exportação DWG/DXF que reproduz a linguagem acima para quem abre o arquivo no ambiente do
escritório:

1. Desenho de elemento: categoria → nível pré-definido do Estructo (seção 3.2 como padrão), cm, escala
   em `$LTSCALE`, TEXTs explodidos, cotas explodidas, tipos de linha mapeados.
2. Prancha e folha de formas: nível → cor ou pena impressa e camada do DXF pelo arquivo único de
   conversão (D-05, 08/11/2026). O `LAYERST.DAT` do escritório pode ser importado para montar esse
   arquivo, mas não é usado diretamente na emissão.

Teste de aceite: o DXF sintético gerado abre no AutoCAD e no TQS (G03 e G11A) e a camada de cada
entidade confere com a tabela.

## 10. Dúvidas abertas

Registradas em `docs/DUVIDAS.md`: D-05 (regra do remapeamento de níveis 2xx → 1..14 e campo 3 do
`LAYERST`), D-06 (perdas no peso do resumo de aço), D-07 (significado de `RD=` na lista desenhada),
D-08 (no exemplo do TQS a seção do pilar sai em 1:20 e a elevação em 1:35; a escala do pilar do
Estructo vem da referência Eberick, a confirmar com ela).
