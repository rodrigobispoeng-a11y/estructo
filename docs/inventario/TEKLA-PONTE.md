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

## Armaduras (TK.4)

`estructo/tekla/armaduras.py` agrupa as barras do detalhamento e as prende às peças; a ponte cria `RebarGroup` e `SingleRebar` com os pontos do eixo.
Depois de criar cada grupo, ela compara a caixa do eixo que o Tekla fez com a esperada, corrige o desvio se houver e avisa se passar de 1 mm. A marca do
conjunto fica em `ESTRUCTO_ID` de cada armadura; se for a mesma no envio seguinte, nada é refeito. O catálogo do Brasil tem CA-25, CA-50 e CA-60.

### De volta (TK.4c)

`ler` devolve cada `SingleRebar` e `RebarGroup` com o eixo de cada barra (`GetRebarGeometries`), a peça, a posição, o aço e a bitola. Malhas e conjuntos
de barras do Tekla não são lidos. `ESTRUCTO_GEO` de cada armadura guarda como ela foi enviada: grupos da peça, posição, aço, bitola, quantidade, centro e
comprimento médios. Sem mudança nesses valores, nada precisa ser comparado.

`estructo/tekla/receber_armaduras.py` liga cada barra à posição do detalhe de onde saiu e a muda no desenho (D-3650). O que veio fica em
`DocumentoDesenho.armadura_tekla`, que o 3D do detalhe usa enquanto a posição não for editada.

## Roteiros que mudam o modelo

Escreva em C#, compilado por `ponte_windows.programa(pasta, fonte)`. No PowerShell, o bloco de script do `AssemblyResolve` é chamado numa thread do Tekla
sem Runspace; o inicializador falha e o canal trava, até reabrir o Tekla (26/12/2026, com `tekla_mudar_armadura`).

## Conferência

TK.4c: `tools/bench/tekla_armaduras_mudadas.py` envia 659 barras, muda quatro posições no Tekla, traz as três que cabem no detalhe e lista a apagada; o último
envio e a última leitura não têm diferença.

TK.4: `tools/bench/tekla_armaduras.py` envia o edifício-exemplo com 5.377 barras em 754 grupos e 357 peças em 27 s, sem nenhuma recusada nem fora do lugar. O
segundo envio não refaz nenhuma.

TK.3: `tools/bench/tekla_formas.py` envia uma sapata chanfrada, uma reta, a viga-alavanca, um tubulão, três escadas (lisa, espinha de peixe e em U) e um muro em L, e compara com o
Tekla: volumes iguais em 4 casas (m³); no tubulão, 0,2 % a menos, porque o alargamento vai com 48 lados. O segundo envio atualiza todas, sem criar
nenhuma.

TK.2: com `tools/bench/tekla_mudar.ps1` (uma viga com outra seção em todos os níveis, um pilar movido 10 cm e uma viga nova, 35 peças), o
`--comparar` trouxe exatamente essas mudanças, e sem mudança nenhuma disse «nada mudou no Tekla».

`tools/bench/tekla_ida_volta.py`, em modelo de teste `EST-…`: o edifício-exemplo vira 341 peças em 4 s, lidas de volta em 2,4 s, com as vigas e os
pilares iguais nos 10 níveis (1 mm). O segundo envio atualiza as 341, sem criar nenhuma. O edifício de aço de teste (I, U, Ue, cantoneira e tubo, com
barras inclinadas) volta igual, com o giro.
