# Referência das lajes (L.1)

Especificação para a Fase L (PLANEJAMENTO 11.6, gate G10L). Resume o que os exemplos e os critérios do TQS V22 mostram
sobre lajes, sem copiar arquivos: os DXFs, os `.DAT` e as listagens ficam fora do repositório (CLAUDE.md). Complementa
o `PADRAO-DESENHO-ARMACAO.md` (camadas, chamada de barra, cotas e símbolos comuns), que vale aqui em tudo o que não
for dito.

Versão 1, de 12/11/2026, feita só com o que já estava extraído:

- o inventário dos DXFs de exemplo do TQS (`REF-TQS\DXF EXEMPLOS`, PR #13);
- a cópia dos arquivos de suporte do TQS V22 (`C:\TQSW\SUPORTE\LAJES` e `NORMAS`, PR #15).

Os dois estão na pasta privada do projeto. O computador do Eng. Rodrigo estava desligado, e a seção 9 lista o que
falta ler nele.

## 1. Fontes

| Fonte | O que mostra | Situação |
|---|---|---|
| `L_3_14_Armacao_positiva_de_lajes.DXF` | Planta de armadura positiva (laje maciça) | Inventário (camadas, textos, blocos); a geometria das barras falta |
| `L_3_15_Armacao_negativa_de_lajes.DXF` | Planta de armadura negativa | Idem |
| `L_3_4_Armacao_de_cisalhamento.DXF` | Estribos de laje nervurada com blocos de EPS | Inventário |
| `A_9_15` e `A_9_16` (plantas de telas positiva e negativa); `A_9_7`, `A_9_9` a `A_9_12` (resumo, listas e esquema de telas) | Telas soldadas | Inventário |
| `L_3_10` e `L_3_11` | Tabela e planta de montagem de vigotas treliçadas | Inventário |
| `L_3_7`, `L_3_8` e `L_3_9` | Laje protendida (armação, tabela e elevação de cabos) | Fora do escopo até o G13 |
| `SUPORTE\LAJES\CRITGRE.DAT`, `LAJEPLAN.DAT`, `NERVURA.DAT` | Critérios padrão da grelha de lajes (maciça e nervurada) | Lidos |
| `SUPORTE\LAJES\FABNER.DAT`, `ENCHTRE.DAT` | Catálogos de fôrmas de nervura e de enchimento de treliçadas (EPS, concreto e cerâmica) | Lidos (catálogo de fôrmas, D-95) |
| `SUPORTE\LAJES\PARESF.DAT`, `DESLAJ.COR` | Desenho de esforços e cores dos níveis | Lidos |
| `SUPORTE\NORMAS\NBR-6118-2014.DAT` e `-2023.DAT`, grupo Lajes | Escolhas normativas do perfil | Lidos |
| Critérios de **armação** de lajes do edifício (editor de critérios do TQS: bitolas, espaçamentos, negativos, ganchos) | O que decide a solução de barras | **Falta** (seção 9) |
| Pranchas de lajes do escritório (D-132) | Padrão próprio do escritório | **Falta** (pedido ao Eng. Rodrigo) |

## 2. Planta de armadura positiva (`L_3_14`)

**Composição.**

- Escala 1:50 (`$LTSCALE` 50; unidade do desenho em cm). Título `<pavimento> - Armadura positiva` (nível 222, altura
  40 = 8 mm no papel) e multiplicador `1X` (nível 202, altura 20).
- Fundo: contorno das lajes e das vigas (nível 253), pilares (`INSPIL` e 225) e direção principal de cada laje
  (bloco `_DIRPRI` no nível 248; três inserções no exemplo).
- Barras (nível 220, cor 4): **uma barra representativa por faixa (região de distribuição)**, com a chamada ao lado,
  a quantidade **daquela faixa** e as medidas dos trechos junto de cada trecho.
  - A mesma posição se repete em várias faixas. No exemplo, N1 aparece 2 vezes (19 barras cada), N2 1 vez e N3 3
    vezes (12 cada); as 14 linhas do nível 220 fecham com isso (2×2 + 1 + 3×3).
  - A quantidade total da posição é a soma das faixas (N1 = 38), e é ela que vai para a tabela de ferros.
  - A frase "cada posição desenhada uma vez" do `PADRAO-DESENHO-ARMACAO.md` (seção 6) e do PLANEJAMENTO 11.6 (item 5)
    deve ser lida como "uma vez por faixa" (D-140).
- Cotas (nível `COTAS`): a faixa coberta pela distribuição vai entre parênteses na linha de cota (`(380)`, `(180)`),
  com marcadores circulares nas pontas.

**Chamada.**

- Formato `<quantidade> N<marca> ø <bitola> C/<espaçamento> C=<comprimento>`, em campos separados. Exemplos
  observados: `19 N1 ø 6.3 C/20 C=220` e `12 N3 ø 6.3 C/15 C=423`.
- Texto na horizontal para as barras em x e girado 90° para as barras em y.
- Os textos das barras estão no nível `VIGAS` (altura 10 = 2 mm). Isso é peculiaridade do exemplo; no Estructo o
  nível vem do esquema de camadas (LAYERST).

**Barras observadas** (o exemplo usa só ø 6.3):

| Posição | Trechos | C | Leitura |
|---|---|---|---|
| N1 | 5 / 215 | 220 | Reta com uma dobra de 5 cm numa ponta (no apoio extremo) |
| N2 | 215 | 215 | Reta sem dobra (entre apoios contínuos) |
| N3 | 4 / 415 / 4 | 423 | Dobras de 4 cm nas duas pontas |

- **Quantidade.** A quantidade de cada faixa bate com a largura dela: 19 barras C/20 em 380 cm, porque 380/20 = 19; 12
  C/15 em 180 cm, porque 180/15 = 12. A regra exata (arredondar, contar ou não a primeira barra, descontar meia distância nas bordas)
  falta conferir na geometria do DXF (D-140).
- **Dobra.** A dobra de 4 ou 5 cm parece ser a altura da laje menos os cobrimentos. Hipótese a conferir nos
  critérios de armação (seção 9).

## 3. Planta de armadura negativa (`L_3_15`)

- Mesma composição da positiva, com o título `<pavimento> - Armadura negativa` e sem a direção principal.
- Cada negativo é desenhado uma vez **por faixa**, atravessando o apoio. No exemplo, N5 aparece 6 vezes, N2 e N3
  2 vezes cada e N4 1 vez, em 31 linhas. A cota até a face ou o eixo do apoio dá o comprimento
  para cada lado: `80.5` e `80` foram observados junto da barra de 180 cm. A chamada é a mesma da positiva.

**Barras observadas:**

| Posição | Trechos | C | Leitura |
|---|---|---|---|
| N2 | 5 / 180 / 5 | 190 | Negativo com dobras para baixo nas duas pontas |
| N3 | 5 / 100 / 5 | 110 | Idem, mais curto (apoio de borda ou vão menor) |
| N5 | 4 / 102 / 4 | 110 | Idem, na outra direção |
| N4 | reta | 1140 | `12 N4 ø 5 C/20`, barra reta longa. Observada e ainda não interpretada (provável armadura de distribuição dos negativos) |

- **Comprimento por lado.** O comprimento de cada lado do apoio ainda não tem regra conhecida. As candidatas são uma
  fração do menor vão (como 0,25·l) ou o diagrama de momentos com a decalagem e a ancoragem da NBR 6118. Isso vem
  dos critérios de armação (seção 9) e da D-140.
- **Negativo nas bordas.** O perfil normativo do TQS (`LAJES_KL4`, negativo nas bordas, e `LAJES_KL18`, negativo nos
  apoios intermediários) traz as duas chaves desligadas por padrão (0). O sentido exato dessas chaves falta conferir
  no editor de critérios.

## 4. Cisalhamento de laje (`L_3_4`)
- Laje nervurada com os vazios de EPS desenhados como blocos (`_VAONER...`, nível `BLOCOEPS`; o nome do bloco
  codifica as dimensões do vazio).
- Os estribos das nervuras aparecem por região, com chamadas como `N2 ø 8 C/10 C=36` e `N1 ø 5 C/20 C=36`, e a
  contagem por nervura no nível `COTAS` (`1 x9` quer dizer 9 nervuras com o grupo 1).
- Entra com a laje nervurada (L.10), não com a maciça.

## 5. Telas soldadas (`A_9_7` a `A_9_16`)

**Plantas.**

- Positiva e negativa, separadas.
- Cada painel é um bloco por designação (`_T011_-_Q335`, `_T002_-_L138`), escalado pelo comprimento.
- Chamada no formato `N<marca> - <designação> - <largura> x <comprimento>` em m, como `N33 - ET53/246 - 1.22 x 5.45`.
- Nas negativas, a tela é cortada em faixas (`1.22 x 2.00`, `2.45 x 2.45`) e girada no ângulo do apoio.

**Designações observadas.**

- Q (quadrada), L (longitudinal) e T (transversal): Q138, Q196, Q335, L138, L196, L246, L335, L503, T335.
- ET e EL (telas especiais e "não padrão", com a bitola e o espaçamento na designação): ET53/246, EL419/94, EL636/283.

**Tabelas.**

- Resumo das telas: aço, designação, painéis, dimensões em m e peso em kgf, com peso total. No exemplo: Q138 com 2
  painéis e 65 kgf, Q196 com 3 painéis e 137 kgf, Q335 com 7 painéis e 552 kgf; painel 2.45 × 6.00 m e peso total
  754 kgf.
- Lista das telas não padrão, lista do esquema e esquema de corte.

A NBR 6118 trata a ancoragem e a emenda das telas nervuradas em 20.5.1 e 20.5.2. Pela D-130, as telas são
alternativa (L.7f) e não o padrão.

## 6. Treliçadas (`L_3_10`, `L_3_11`)

**Tabela de vigotas.** As colunas são:

- laje e vigota;
- número de vigotas;
- vãos e apoios: apoio à esquerda, vão livre, apoio à direita, total, em cm;
- treliça (como TR08644, TR12645), com comprimento unitário e total;
- armadura adicional: número, ø, apoios esquerdo e direito, comprimento unitário e total.

**Planta de montagem.** Mostra as vigotas e o enchimento. O catálogo de enchimentos é o `ENCHTRE.DAT` (EPS
unidirecional e bidirecional por altura, concreto e cerâmica).

Entram com a L.10.

## 7. Critérios de análise e normativos já lidos

Estes valores servem ao **L.3** (esforços por faixa) e à frente de Análise (grelha do pavimento, K.3). Aqui eles só
ficam registrados. Os valores são os padrões da instalação do TQS V22; cada escritório pode mudá-los no edifício.

**Malha da grelha de lajes maciças (`LAJEPLAN.DAT`).**

- Espaçamento de 35 cm nas duas direções.
- Barra mínima de 30 cm e distância mínima de 5 cm da barra ao contorno.
- Divisor de torção 6 em todas as barras.
- Momentos com **Wood-Armer** ligado (candidato ao critério declarado dos momentos volventes da 11.6, item 1).
- Barras rígidas dentro do pilar.
- Plastificação nos extremos das barras e sobre pilares no meio da laje, com divisor de inércia 40.
- Apoio elástico independente por barra.

**Grelha geral (`CRITGRE.DAT`).**

- Poisson 0,2.
- Engastamento parcial de vigas 0,9.
- Multiplicador de deslocamento vertical para deformação lenta 2,5.
- Comprimento máximo de barra de 1 m para lajes e vigas.

**Nervuradas (`NERVURA.DAT`).**

- Seção T gerada.
- Trechos maciços discretizados em 4 nervuras.
- Divisores próprios de torção e flexão nos capitéis.

**Perfil normativo do TQS** (`NORMAS\NBR-6118-2014.DAT` e `-2023.DAT`):

- Grupo Lajes: do perfil 2014 para o 2023 mudam só duas escolhas, a **norma de punção** (2 → 5) e a **norma de
  ancoragem** (3 → 6). As demais são iguais: cisalhamento, armadura mínima, mesa-alma de 1,5 e flexão pela NBR.
- Grupo Formas (`PARFOR_*`), espessuras mínimas: 7 cm (absoluta), 8 cm (cobertura sem balanço), 10 cm (balanço) e 4 cm (mesa de
  nervurada). A conferência é contra a NBR 6118, 13.2.4.1 e 13.2.4.2, na edição do projeto.
- Grupo Pórtico (`CRITPOR_*`): não linearidade física das lajes no pórtico 0,3.

**Itens da NBR 6118 que cada etapa usa.** Só o número; o texto fica fora do repositório:

| Etapa | Itens |
|---|---|
| Geometria | 13.2.4 (espessuras mínimas) e 14.7.2.2 (vão efetivo) |
| Análise | 14.7.3 a 14.7.8 (análise de placas, reações, nervuradas, lisas) |
| ELU e ELS | 19.2, 19.3.1, 19.3.2 e 19.3.3 (mínimas e máximas) |
| Cortante e punção | 19.4 (cortante) e 19.5 (punção) |
| Detalhamento | 20.1 (prescrições gerais), 20.2 (bordas livres e aberturas), 20.3 (lajes sem vigas), 20.4 (punção) e 20.5 (telas) |
| Deslocamentos | 13.3 (limites) |

## 8. Casos CT-25 (proposta)

Os casos do CT-25 são pavimentos pequenos, montados no TQS V22 pelo Eng. Rodrigo (ou por sessão no computador dele) e
no Estructo, e comparados nos itens do PLANEJAMENTO 16:

- momentos por faixa;
- As por faixa;
- posições;
- comprimentos;
- massa por bitola.

Os modelos e as listagens do TQS ficam no repositório privado `estructo-baselines`, como os demais casos (PROTOCOLO-TQS).
A geometria abaixo é **proposta** para a validação. As tolerâncias são aprovadas antes do primeiro caso (L.11).

Comum a todos, salvo dito no caso:

- concreto C30, CA-50 e CA-60 para ø 5;
- classe de agressividade II;
- pé-direito de 3,0 m;
- vigas 20 × 50 e pilares 20 × 40;
- carga permanente de 1,0 kN/m² e acidental de 2,0 kN/m² além do peso próprio;
- lajes maciças de h = 10 cm.

| Caso | Situação | Geometria | O que testa |
|---|---|---|---|
| CT-25a | Maciças contínuas | 2 × 2 lajes de 4,0 × 5,0 m entre vigas | Positivos nas duas direções, negativos nos apoios internos, bordas apoiadas, armadura de canto nos cantos externos |
| CT-25b | Balanço | CT-25a com uma varanda de 1,5 m em balanço numa borda (h = 12) | Negativo do engaste do balanço, ancoragem na laje interna |
| CT-25c | Borda livre | Uma laje de 4,0 × 5,0 m com uma borda sem viga | Grampos em U na borda livre (20.2) |
| CT-25d | Furo | CT-25a com um furo de 60 × 60 cm numa laje | Reforço em volta da abertura (20.2) |
| CT-25e | Rebaixo | CT-25a com uma laje rebaixada em 10 cm (banheiro) | Negativo interrompido no desnível e ligação |
| CT-25f | Espessuras diferentes | CT-25a com uma laje de h = 14 ao lado de h = 10 | Altura útil diferente e negativo comum ao apoio |
| CT-25g | Lisa com punção (depois) | Laje lisa de h = 20 sobre pilares 40 × 40 em malha de 6 × 6 m | Punção (19.5), armadura contra colapso progressivo |
| CT-25h | Nervurada (depois) | Fôrma de nervura do catálogo, vão de 7 m | Nervura como T, capa, estribos (L_3_4) |
| CT-25i | Treliçada (depois) | Vigotas TR08644 em vão de 4 m | Tabela de vigotas e armadura adicional (L_3_10) |

O CT-25a a f são da primeira versão (maciça, D-130). O g a i entram com a L.10.

## 9. O que falta ler no computador do Eng. Rodrigo

Fica para quando o computador voltar (pasta aprovada `Estructo_v0.1` e `C:\TQSW`):

1. **Critérios de armação de lajes** do TQS V22. São os arquivos de critérios do subsistema Lajes de um edifício (por
   exemplo, o `MODELO-PADRÃO-ESTRUCTO`) e o padrão da instalação. Eles definem:
   - bitolas permitidas e espaçamentos (múltiplos, máximo e mínimo);
   - comprimento dos negativos;
   - dobras e ganchos nas pontas;
   - barras nas bordas;
   - armadura de canto;
   - comprimento comercial e emendas.

   Resolve a D-140 e as hipóteses das seções 2 e 3.
2. **A geometria dos DXFs `L_3_14` e `L_3_15`.** Faltam a posição de cada barra em relação aos apoios, o início e o
   fim das faixas e o comprimento de cada lado dos negativos. Hoje só há o inventário (camadas, textos e blocos).
3. **As pranchas de lajes do escritório** (D-132), que podem mudar as escolhas acima. Pedido ao Eng. Rodrigo.
4. **O CT-25 no TQS:** montar os casos a a f e extrair as listagens de lajes para o `estructo-baselines`. Proposta:
   um item `[validação]` próprio antes do L.11 (ainda não está no ROADMAP).

O inventário da instalação (`docs/inventario/TQSW.md`, PR #15), que a 11.6 indica como fonte do L.1, já foi usado
na seção 7 pela cópia privada do `SUPORTE`.
