# Ponte com o Tekla Structures

Estudada e conferida no Tekla Structures 2025 SP4, ambiente Brasil, em 25/12/2026 (TK.1). Nenhuma biblioteca nem modelo do Tekla fica no repositório.

## Como funciona

1. `estructo/tekla/ponte/PonteTekla.cs` é compilado no computador do usuário, uma vez por versão do Tekla, pelo compilador do .NET Framework 4 do
   Windows contra as bibliotecas do Tekla instalado. O programa fica em `%LOCALAPPDATA%\Estructo\tekla`.
2. `estructo/tekla/ponte_windows.py` chama esse programa: `info`, `catalogo`, `ler` e `gravar`. As peças passam num arquivo JSON (`formato:
   "estructo-tekla"`, mm e graus).
3. `estructo/tekla/enviar.py` transforma o edifício nas peças; `receber.py` transforma as peças em edifício. Nenhum dos dois precisa do Tekla.

O Tekla precisa estar aberto, com a conta da pessoa e um modelo carregado; a janela pode ficar minimizada. A ponte não salva o modelo.

Pela IA (TK.6), os mesmos comandos estão em `estructo/aplicacao/catalogo_tekla.py`; o que muda algo passa pela janela da ponte, com a pessoa
(D-3332).

## Identificação das peças (propriedades do usuário)

| Propriedade | Conteúdo |
|---|---|
| `ESTRUCTO_ID` | elemento:pavimento:ocorrência, com o trecho quando a viga ou a laje se divide |
| `ESTRUCTO_TIPO` | Pilar, Viga, Laje, Barra:função, Bloco, Estaca… |
| `ESTRUCTO_PAV` | nome e cota do nível |
| `ESTRUCTO_GEO`, `ESTRUCTO_SEC` | a geometria e a seção como a peça foi enviada, para saber de que lado ela mudou (menos de 80 caracteres cada) |

A malha usa `ESTRUCTO_ID = "Estructo"`, porque o nome dela não fica gravado. As peças de corte também não guardam propriedades: o furo é
reconhecido pelo nome `FURO ESTRUCTO`.

## O registro das peças (TK.2b)

`Edificio.ponte_tekla` (`estructo/tekla/vinculo.py`) guarda no projeto o GUID de cada peça do edifício no Tekla. O GUID não muda quando a peça é movida
nem quando o modelo é salvo. Com ele a peça feita no Tekla e movida é a mesma, e a que falta foi apagada lá.

- Cada envio grava a sua marca na malha do modelo (`ESTRUCTO_ENVIO`). Se o modelo foi fechado sem salvar, a marca é a do envio anterior, e o que só o
  último envio criou não conta como apagado.
- A cópia feita no Tekla leva as propriedades da original. Só a peça de GUID conhecido fica com a identificação; a cópia vale como peça nova.
- Outro modelo aberto, sem nenhuma peça conhecida: o registro não vale.

## Convenções medidas no Tekla

- O eixo Y do sistema da peça é a altura da seção. Sem rotação, ela aponta para cima nas peças deitadas e para −X nas verticais.
- U e Ue abrem para o lado do produto eixo × altura, com a alma do lado oposto; na cantoneira o canto fica do lado contrário à altura.
- Viga e laje deitadas são lançadas pela linha de cima. O lado que põe a peça para baixo é conferido pelo sólido e trocado se preciso.
- A viga em cantoneira vai pela linha do meio: o Y dela corre na largura, e o lançamento pela linha de cima a deslocava meia aba para o lado e meia para
  cima (medido em 26/12/2026). O T, o I de mesas diferentes e a cantoneira de abas desiguais ficam no lugar e do lado certo, como pilar e barra;
  o T e o I, também como viga (18 peças, `tools/bench/tekla_perfis_do_escritorio.py`).
- Os NC só saem com o modelo numerado, e a API não numera: é pela tela. O NC da cantoneira paramétrica segue a ordem das abas no nome, e o do T
  tem a mesa na face v e a alma na o (medido em 26/12/2026; D-3575).
- A cantoneira paramétrica `Lh*b*t` do Tekla tem os cantos vivos, sem os raios: na L 150 × 90 × 10, 0,79 % a menos de volume, e a caixa da peça girada
  passa até 2,6 mm.
- O que não é prisma de prumo vai como `ContourPlate` cortada por planos (`CutPlane`): a sapata chanfrada em planta, com quatro cortes; o lance de
  escada e o muro pelo perfil, em pé, com a largura ou o comprimento como espessura (`estructo/tekla/malhas.py`). O corte tira o lado da normal do
  plano. Os planos não têm nome no Tekla: no reenvio dessas peças, os que estiverem nelas são refeitos.
- Uma propriedade do usuário guarda até 79 caracteres. A identificação que passa disso leva o pavimento encurtado.
- A ponte calcula a rotação a partir do vetor da altura e confere a peça depois de criada; se não bater, avisa.
- Espessuras de alma e mesa faltam nos relatórios da peça; vêm do catálogo de perfis.

## Fundações na volta

`estructo/tekla/receber_fundacoes.py`. É fundação a peça marcada assim, a de nome conhecido (sapata, bloco, estaca, footing, pile), a placa em que um
pilar nasce e a que tem estacas embaixo. Com estacas é bloco; sem elas, sapata. O chanfro sai do volume da peça (D-3213).

Tubulão (peças redondas de mesmo eixo, ou nome com «tubul» ou «caisson»), viga-alavanca («alavanca», «equilíbrio», «strap») e sapata corrida também
voltam (D-3215). O «Atualizar pelo Tekla» compara todas; as que o edifício já conhece pelo GUID seguem fundações mesmo longe do pilar.

## Pilar inclinado e escada helicoidal (TK.3c)

O lance do pilar inclinado é um `Beam` do tipo COLUMN na reta do eixo, mais comprido que o lance e cortado na horizontal por dois `CutPlane`, nos níveis.
A linha de centro que a API devolve é a da peça sem os cortes; as cotas saem do sólido. Posto a prumo aqui, o reenvio tira os dois planos.

A helicoidal são placas (`estructo/tekla/helicoidal.py`) com `ESTRUCTO_TIPO = "Escada helicoidal"`, juntas num `Assembly`.

## Perfil curvo (AS.4m)

`PolyBeam` de três pontos, com o do meio `CHAMFER_ARC_POINT` (`estructo/tekla/curvas.py`). O giro da seção e a leitura dele saem da caixa e do centro de
gravidade do sólido, porque o repouso da seção nessa peça não está documentado (D-3732). Conferido no Tekla
2025 SP4 com `tools/bench/tekla_curvos.py`. O `VOLUME` que ele informa na peça curva usa o comprimento da face de dentro da curva.

Com ligações nas pontas (AS.4u), a peça acaba no corte ou, fora do esquadro, passa dele e é cortada por um `CutPlane`. A caixa e o centro que a ponte confere
são os da peça sem os planos. Conferido no Tekla 2025 SP4 com `tools/bench/tekla_curvos_cortados.py`: caixa a até 1,0 mm da do 3D (D-3732).

## Armaduras (TK.4)

`estructo/tekla/armaduras.py` agrupa as barras do detalhamento e as prende às peças; a ponte cria `RebarGroup` e `SingleRebar` com os pontos do eixo.
Depois de criar cada grupo, ela compara a caixa do eixo que o Tekla fez com a esperada, corrige o desvio se houver e avisa se passar de 1 mm. A marca do
conjunto fica em `ESTRUCTO_ID` de cada armadura; se for a mesma no envio seguinte, nada é refeito. O catálogo do Brasil tem CA-25, CA-50 e CA-60.

### De volta (TK.4c a TK.4f)

`ler` devolve cada `SingleRebar` e `RebarGroup` com o eixo de cada barra (`GetRebarGeometries`), a peça, a posição, o aço e a bitola. Malhas e conjuntos
de barras do Tekla não são lidos. `ESTRUCTO_GEO` de cada armadura guarda como ela foi enviada: grupos da peça, posição, aço, bitola, quantidade, centro e
comprimento médios. Sem mudança nesses valores, nada precisa ser comparado.

`estructo/tekla/receber_armaduras.py` liga cada barra à posição do detalhe de onde saiu e a muda no desenho (D-3650). O que veio fica em
`DocumentoDesenho.armadura_tekla`, que o 3D do detalhe usa enquanto a posição não for editada.

- Forma e comprimento: `estructo/desenho/forma_no_desenho.py` acha o giro que leva a barra do 3D ao ferro desenhado e leva a mudança com ele (D-3651).
- Faixas: as barras lidas são repartidas pelas faixas do detalhe (D-3652). Na junção de duas faixas o 3D tem duas barras no mesmo lugar, como o detalhe conta.
- As sem `ESTRUCTO_ID` são feitas no Tekla: `estructo/tekla/armaduras_novas.py` as põe como posições novas e guarda os GUIDs delas (D-3653). Na laje, `estructo/aplicacoes/ferro_na_laje.py` as
  desenha no lugar delas na planta (D-3656).
- Só parte das barras: `estructo/tekla/partes.py` separa as que mudaram numa posição nova (D-3654). Ela guarda em `"de"` o número antigo, que as barras têm no
  Tekla até o envio seguinte.
- Barras do cálculo nas plantas de laje: `estructo/tekla/barras_da_laje.py` diz de que barra daqui é cada lida, pelo lugar, e `estructo/tekla/faixas_da_laje.py` refaz as
  faixas que mudaram (D-3657). O registro guarda, por ferro, os eixos, a bitola de antes (`era`) e a laje, para o 3D não mexer nas outras camadas nem na laje vizinha.

## Roteiros que mudam o modelo

Escreva em C#, compilado por `ponte_windows.programa(pasta, fonte)`. No PowerShell, o bloco de script do `AssemblyResolve` é chamado numa thread do Tekla
sem Runspace; o inicializador falha e o canal trava, até reabrir o Tekla (26/12/2026, com `tekla_mudar_armadura`).

## Ligações metálicas (TK.5)

| Estructo | Tekla |
|---|---|
| `ChapaMetalica` | `ContourPlate` com o perfil `PL{espessura}`, no plano do meio; os furos que não são de parafuso, como cortes redondos |
| `ParafusosMetalicos` | um `BoltXYList` para cada conjunto de peças que o grupo aperta; é ele que fura as peças |
| chumbador | barra redonda (`Beam` ou, com o gancho, `PolyBeam`) e o furo na chapa |
| `SoldaMetalica` | um `Weld` para cada par de peças |
| cortes e recortes das macros | a ponta da peça, `CutPlane` na ponta esquadrejada e `BooleanPart` nas mesas recortadas, com o canto de dentro em `CHAMFER_ROUNDING` (MET.28i), a pelo menos 1,25 mm da mesa: mais perto que isso o Tekla pode deixar mesa (MET.28l) |

- O grupo de parafusos é lançado num plano de trabalho com o eixo z na direção do parafuso, e a ponte confere o lugar de cada um (1 mm).
- `ESTRUCTO_ID` identifica o grupo e a solda, `ESTRUCTO_GEO` guarda a marca do envio e `ESTRUCTO_SEC`, um resumo que a leitura refaz: diferente, mudou no Tekla.
- A norma do parafuso sai do catálogo (`CatalogHandler.GetBoltItems`), pela classe no nome e o diâmetro.
- Na `ContourPlate` de aço o Tekla dá `HEIGHT` como o menor lado e `WIDTH` como a espessura; `PLATE_THICKNESS` vem zero. Vale a medida que confere com o
  volume dividido pela área (`marca.espessura_da_chapa`).
- `GetFatherComponent` diz a macro do Tekla que fez cada peça. `estructo/tekla/componentes.py` tem o tipo de ligação do Estructo que corresponde a ela.
- `Connection.GetPrimaryObject` e `GetSecondaryObjects` dão as peças que o componente liga; a leitura as leva em `componente.pecas`, a principal primeiro.
- No Tekla em português o nome interno do componente vem vazio: vale o número, e a comparação das chapas e dos furos confirma o tipo.
- Alguns componentes afastam a chapa do plano do próprio contorno: o lugar dela vem do centro da peça.
- O arco de uma `PolyBeam` que não cabe no trecho, mesmo por milésimos de milímetro, deixa a peça sem sólido e sem aviso (volume zero, invisível). O
  gancho do chumbador vai com o raio 0,05 mm menor.
- A viga chega soldada por partes (alma e cada mesa), e a placa de base costuma ter furos sem parafuso nem chumbador (D-3333).
- `componente.guid` é o do componente. O registro do edifício liga esse GUID à ligação e guarda os parâmetros lidos (TK.5c); as peças dele podem mudar de GUID.
- `PonteTekla componentes` muda atributos de um componente (`SetAttribute`, `Modify`) e devolve os que ele tinha (TK.5d). O tipo conta: inteiro, medida e texto se
  guardam à parte. O atributo em branco é o menor inteiro (−2147483648) ou o texto vazio.
- Atributos conferidos no Tekla 2025, nos componentes 144, 146, 1042 e 1003 (D-3335): `tpl1` espessura, `mat` aço, `diameter` e `screwdin` parafuso, `nb`/`lbd` linhas e espaçamentos ("80 100"), `nw`/`lwd`
  colunas, `rb1`/`rb2`/`rw1`/`rw2` bordas, `lba` com `lbtyp` 1 do topo da viga ao primeiro parafuso, `lwa` com `lwtyp` 2 do meio, `bpl1`/`hpl1` lados da placa de base.
  `lba` cresce para baixo; negativo é acima do topo. No 1003, `tpl1` e `tpl2` são os dois lados. No 77, `tpl1` são as talas da alma, `tpl2` a de fora da mesa de cima e `tpl6` as
  de dentro dela; `tpl4` e `tpl5` põem calços.
- Soldas (`w1_size`…): no 29 e no 144, `w1` a `w3`; no 101 e no 103, `w1`; no 31, `w4` a `w6` (a viga) e `w3` (os enrijecedores); no 1004, `w1` a `w3`; no 146, `w5_size` é a da chapa no apoio, só um dos lados; no 1042, `w1_size` são todas; no 1003, `w1` a `w3`, duas a duas. O Tekla às vezes troca a ordem das peças ao refazer.
- Na viga inclinada, a chapa do 146 é um paralelogramo: os lados a prumo e as bordas de cima e de baixo paralelas à viga. As bordas e `lba` são medidas perpendiculares à viga, e os
  espaçamentos dos furos, na vertical (D-3820). A viga é cortada a prumo, com a folga na horizontal.
- Com `nw` = 2 as linhas de furos do 146 inclinado ficam na horizontal. O tipo da solda é `w1_type`, com a numeração do `w1_size`: 10 filete, 4 bisel (D-3822).
- O 128 solda a viga ao pilar em bisel (`WELD_TYPE_BEVEL_GROOVE_SINGLE_BEVEL_BUTT`, dos dois lados, sem medida), a 2 mm da mesa, e faz cortes de acesso na alma (D-3821).
- A leitura traz `componentes`, os GUIDs de todos eles, para separar o apagado do que ficou sem peças.
- A chapa lançada como `Beam` tem em `HEIGHT` o menor lado, que pode ser o comprimento: a largura é a do perfil (`CH12*500`).
- `tools/bench/tekla_componentes_daqui.py` muda um atributo por vez, anota o que cada um move e depois envia mudanças feitas no Estructo (TK.5d).
- `tools/bench/tekla_componentes.py` põe cada componente entre peças de teste, lê e tira, sem salvar; `tekla_componentes_lidos.py` passa a leitura pela
  importação, sem o Tekla, e diz a ligação que saiu ou o motivo de ficar solta.

A ponte se compila sem o Tekla, para conferir o código, com o `mcs` do Mono e os pacotes `Tekla.Structures*` do NuGet como referências.

## Conferência

TK.4f (28/12/2026): `tools/bench/tekla_faixas_da_laje.py`, uma rodada sem salvar (37 s, 185 barras da laje L1). Tudo veio certo: 15 das 53 barras da N1 positiva com ø10
viraram a N3, a N2 passou de 14 para 18 barras, a N1 negativa foi de ø6,3 a ø8 nas quatro armaduras e o reforço a 45° virou a N4. Depois de trazer, e depois de reenviar,
nada apareceu como mudado. A primeira leitura trouxe de novo uma viga que não era do teste, V1 na fundação, como na TK.4e; a origem não foi confirmada.

TK.4e (27/12/2026): `tools/bench/tekla_armaduras_parte.py`, uma rodada sem salvar. Tudo veio certo: parte das barras da sapata e do pilar, limites das faixas da viga e
armadura nova na laje. A primeira leitura trouxe também uma viga que não era do teste, provavelmente a viga solta do modelo; não foi confirmado.

TK.4d (27/12/2026): `tools/bench/tekla_armaduras_forma.py`, uma rodada sem salvar. As 470 barras de dois detalhes e as 40 da viga, com três faixas e duas barras
repetidas nas junções (espaço 0), foram lidas como enviadas. As abas da S3 N1 vieram (C 702 → 722), a armadura feita lá virou a S3 N3, e o reenvio não a repetiu. Os
estribos do P2 não vieram, porque o estribo e o grampo fecharam em espaçamentos um pouco diferentes: corrigido depois, com as quantidades lidas (220 e 214) no teste.
Na segunda rodada (`--faixas`, 83 s), vieram os
estribos do P2 em todos os lances (N2 183 → 220, N3 178 → 214) e a faixa do meio da viga (28 → 31), e a leitura seguinte não achou diferença.

TK.4c: `tools/bench/tekla_armaduras_mudadas.py` envia 659 barras, muda quatro posições no Tekla, traz as três que cabem no detalhe e lista a apagada; o último
envio e a última leitura não têm diferença.

TK.4: `tools/bench/tekla_armaduras.py` envia o edifício-exemplo com 5.377 barras em 754 grupos e 357 peças em 27 s, sem nenhuma recusada nem fora do lugar. O
segundo envio não refaz nenhuma.

TK.5: `tools/bench/tekla_ligacoes.py` envia um galpão com 11 ligações (40 peças, 40 parafusos e 11 soldas) em 1 s; as 15 chapas voltam iguais.

AUD: `tools/bench/tekla_muda_forma.py` confere, no sólido do Tekla, a armadura da peça que muda de forma, o recorte das mesas em I e em U (0° e 180°), a troca
do diâmetro do parafuso e o gancho do chumbador.

TK.3: `tools/bench/tekla_formas.py` envia uma sapata chanfrada, uma reta, a viga-alavanca, um tubulão, três escadas (lisa, espinha de peixe e em U) e um muro em L, e compara com o
Tekla: volumes iguais em 4 casas (m³); no tubulão, 0,2 % a menos, porque o alargamento vai com 48 lados. O segundo envio atualiza todas, sem criar
nenhuma.

TK.2: com `tools/bench/tekla_mudar.ps1` (uma viga com outra seção em todos os níveis, um pilar movido 10 cm e uma viga nova, 35 peças), o
`--comparar` trouxe exatamente essas mudanças, e sem mudança nenhuma disse «nada mudou no Tekla».

`tools/bench/tekla_ida_volta.py`, em modelo de teste `EST-…`: o edifício-exemplo vira 341 peças em 4 s, lidas de volta em 2,4 s, com as vigas e os
pilares iguais nos 10 níveis (1 mm). O segundo envio atualiza as 341, sem criar nenhuma. O edifício de aço de teste (I, U, Ue, cantoneira e tubo, com
barras inclinadas) volta igual, com o giro.
