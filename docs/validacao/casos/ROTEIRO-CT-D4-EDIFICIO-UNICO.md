# CT-D4 — Edifício único com todos os casos pendentes do TQS

**13/11/2026 • Pedido do Eng. Rodrigo (12/11/2026 21h46, Cuiabá): "rodar tudo de uma vez em um mesmo edifício" •
Referência de paridade: TQS V26.8.42 • Complementa `ROTEIROS-DECISOES-TQS.md` (CT-D1 a CT-D3)**

Um edifício só, lançado e processado uma vez, entregue como pasta inteira do TQS, sem capturas. O agente lê os
arquivos e compara. Nada aqui é saída do TQS. As saídas ficam fora do repositório, na pasta privada do projeto
(`estructo/privado/CT-D/CT-D4/`).

Croqui: `CT-D4-croqui.png` (nesta pasta).

## 1. O que o edifício decide

| Parte do edifício | Dúvida | Frente |
|---|---|---|
| Piso 1, laje lisa com pilares internos sem viga (P7, P8 e P9) | D-97 e D-94: G11, G13 e G14 no pilar no meio da laje; D-186 (mola G11 medida) | Análise |
| Piso 2, nervurada com três capitéis (2,20 centrado, 1,60 centrado, 2,20 deslocado) | D-99: linhas e larguras da grelha no capitel; trecho maciço junto da viga | Análise |
| Escada reta da Fundação ao Piso 1 | D-114 (escada na grelha ou só como carga) e D-115 (peso próprio do lance) | Volumetria |
| Pilar-parede P6 (20 × 200) numa ponta, que faz a planta girar com o vento em y | D-215: sinal do Mz com valor diferente de zero | Blocos |
| Piso 3, lajes treliçadas unidirecional e bidirecional e laje PavPlus (pedido de 13/11/2026 01h18) | Grelha, peso próprio e catálogo dos tipos que o escritório mais usa (D-95, D-96, D-99 para a treliçada; PavPlus sem dúvida aberta ainda) | Análise e Lajes |
| Shaft atravessando os três pisos e furos em cada tipo de laje (pedido de 13/11/2026 01h19) | Como o TQS trata aberturas na grelha, no peso próprio, nas cargas e na punção | Análise e Lajes |
| Opcional: blocos sobre estacas no P3 e no P8 | Referência do TQS para a frente de blocos (D-200 a D-213) | Blocos |

## 2. Lançamento

Igual ao CT-D1 salvo o que está aqui: C30, CA-50, granito, cargas em tf e tf/m², **critérios no padrão** (não mudar
nenhum), peso próprio ligado.

- **Pavimentos:** Fundação (0,00), Piso 1 (3,00), Piso 2 (6,00) e Piso 3 (9,00, cobertura). Pé-direito 3,00 nos três.
- **Pilares** em malha de 5 × 3 eixos, x = 0, 5, 10, 15, 20 e y = 0, 5, 10 (vãos de 5,00 m), numerados P1 a P5 em
  y = 0, P6 a P10 em y = 5 e P11 a P15 em y = 10. Todos 30 × 30, da Fundação ao Piso 3, base no padrão, **exceto o P6**,
  que é um pilar-parede de **20 (x) × 200 (y)** centrado em (0; 5), lançado como pilar comum, sem discretizar.
- **Vigas:** as de borda, 15 × 50, no contorno dos três pisos (y = 0, y = 10, x = 0, x = 20). Nos Pisos 1 e 2, nenhuma
  viga interna; no Piso 3, duas (ver abaixo).
- **Piso 1:** laje lisa maciça de 20 cm em todo o painel de 20 × 10 m. Cargas: permanente 0,20 tf/m², acidental
  0,30 tf/m².
- **Piso 2:** laje nervurada em todo o painel, com uma fôrma de **60 × 60** do catálogo do TQS e nervuras a 0° e 90°
  (anotar o nome da fôrma). Capitéis maciços na altura total da laje:
  - P7: 2,20 × 2,20 m centrado no pilar;
  - P8: 1,60 × 1,60 m centrado no pilar;
  - P9: 2,20 × 2,20 m com o centro em (15,30; 5,00), ou seja, deslocado 0,30 m em +x.
  Cargas: permanente 0,20 tf/m², acidental 0,30 tf/m².
- **Piso 3:** vigas internas 15 × 50 em y = 5 (de x = 0 a 10) e em x = 10 (de y = 0 a 10). Três lajes:
  - L1 (x 0 a 10, y 0 a 5): **treliçada unidirecional**, vigotas na direção y (vão de 5 m), enchimento e altura
    que o escritório usa (anotar o nome no catálogo);
  - L2 (x 0 a 10, y 5 a 10): **treliçada bidirecional**, mesmo enchimento;
  - L3 (x 10 a 20, y 0 a 10): **PavPlus** (sistema da Impacto Protensão: laje lisa nervurada protendida, cubetas
    61 × 61 cm). No TQS: laje nervurada T com a fôrma do fabricante Impacto do catálogo (V21 em diante), **h = 10 +
    capa 10 = 20 cm** (ou a altura que o escritório mais usa; anotar). Distribuir as cubetas e **retirar as cubetas em
    volta do P9** para formar a região maciça sobre o pilar, como o escritório faz (sugestão: 4 × 4 módulos, 2,44 ×
    2,44 m, centrada no P9). Junto das vigas de borda, a modulação ajusta como de costume.
  - **Protensão da L3 (opcional, se o módulo de lajes protendidas estiver à mão):** RPU e RTE como no padrão do
    escritório, com cabos concentrados na faixa do P9 numa direção e distribuídos na outra. Se ficar de fora, a L3
    vai só com a armadura passiva, e a parte de protensão fica para outra rodada. O P9 fica dentro dela, sem viga. Se o
    PavPlus exigir viga ou capitel, fazer como no escritório e anotar.
  Cargas: permanente 0,20 tf/m², acidental 0,30 tf/m² nas três.
- **Aberturas:**
  - shaft de 1,20 (x) × 0,80 (y) m, de x = 12,00 a 13,20 e y = 7,50 a 8,30, nos três pisos (laje lisa, nervurada e
    PavPlus);
  - Piso 1: furo de 0,20 × 0,20 m com a borda a 0,30 m da face direita do P8 (x = 10,45 a 10,65, y = 4,90 a 5,10),
    para ver o efeito na punção;
  - Piso 2: furo de 0,60 (x) × 1,20 (y) m que corta nervuras, de x = 6,50 a 7,10 e y = 1,80 a 3,00;
  - Piso 3: furo de 0,60 × 0,60 m que corta vigotas na L1, de x = 3,00 a 3,60 e y = 2,80 a 3,40.
- **Escada** reta de um lance, da Fundação ao Piso 1, fora da planta, junto da viga de y = 0: largura 1,20 m, de x = 2,00
  a 3,20, subindo de y = −4,48 (cota 0) até y = 0 (cota 3,00). Espelho 17,6 cm (17 espelhos), piso 28 cm (16 pisos),
  laje de 10 cm. Apoio embaixo no terreno (cota 0, se o TQS pedir) e em cima na viga de y = 0. Carga acidental de
  0,30 tf/m² na escada e nenhuma outra carga.
- **Vento** NBR 6123: V0 = 30 m/s, categoria IV, classe A, S1 = S3 = 1,0, nos ângulos padrão (0°, 90°, 180°, 270°).
  **Desaprumo** ligado.
- **Opcional, se o módulo de fundações estiver à mão:** bloco sobre 4 estacas no P8 e bloco sobre 2 estacas no P3
  (estaca escavada Ø 30 cm, carga admissível 30 tf, espaçamento padrão do TQS). Os outros pilares ficam sem fundação.

## 3. Processamento

1. Processamento global com tudo: grelha dos três pisos, pórtico espacial (ELU e ELS), vigas, pilares e lajes. Se
   lançou os blocos, também as fundações.
2. Pórtico-TQS → **Planta de cargas**, com os casos simples **2 a 12** marcados (peso próprio, permanentes,
   acidentais, quatro ventos e quatro desaprumos), as seis colunas (Fx, Fy, Fz, Mx, My, Mz), sistema Global, sem
   "Valores em módulo", majorador 1. Deixar o desenho gerado na pasta do edifício.
3. Compactar a **pasta inteira do edifício** (zip ou rar), do jeito que o TQS deixou.

## 4. Onde entregar

Mandar o arquivo compactado aqui, na thread, como nas rodadas do CT-D1. Esse caminho já funcionou ontem e não depende
de acesso remoto ao Predator.

## 5. O que o agente lê e o que espera

### 5.1 D-97 e D-94 — laje lisa sobre os pilares P7, P8 e P9 (Piso 1)

No `.GRE` do Piso 1, em volta do P8: as barras de laje que chegam às faces do pilar, os nós e as restrições (mola em
cada nó de face, ou um nó no centroide), as barras dentro do pilar (material RIGID ou inércia alta, que é o G14) e as
seções com o divisor de plastificação (G13). No `GREFOR.LST`: os critérios G11, G13 e G14 em uso e a conta da mola.

Esperado com o padrão do V26 (no CT-D1, apoio elástico independente da laje no pilar ligado, divisor 4): uma mola por
barra de laje na face do pilar, com a fórmula da D-186 (pilar fictício de largura igual à da barra de laje e d = corda;
Σ = 1/3,00 + 1/3,00 no Piso 1, que tem lance acima). Com P7, P8 e P9 iguais no Piso 1, as molas dos três devem ser
iguais. Se não forem, a malha da laje muda de um pilar para outro, e o `.GRE` mostra como.

### 5.2 D-99 — linhas da grelha nos capitéis (Piso 2)

No `.GRE` do Piso 2, em cada capitel: as coordenadas das linhas da grelha em x e em y, as larguras das barras do
capitel (seções com flexão / 1,6 e torção / 6, D-99) e a distância da primeira nervura à face do capitel. No LDF do
Piso 2: os `VNERV` e o `CAPITEL`.

Com intereixo e = 0,60 e linhas a e/2 = 0,30 dentro do capitel (a regra lida no FOR0004M do Mod-Padrão):

| Capitel | Largura / 0,30 | O que decide |
|---|---|---|
| P7, 2,20 centrado | 7,33 | Se o TQS arredonda para 7 intervalos (largura 0,314) ou 8 (0,275), ou mantém 0,30 e deixa sobra na borda |
| P8, 1,60 centrado | 5,33 | O mesmo com outra sobra, para ver se a regra se repete |
| P9, 2,20 deslocado 0,30 | 7,33 | Se as linhas seguem o capitel ou a malha das nervuras do pano |

O trecho maciço junto das vigas de borda (o "4 nervuras" da D-99) aparece nas barras entre a viga e o primeiro vazio
inteiro, nos quatro lados.

### 5.3 D-114 e D-115 — escada

No `.GRE` do Piso 1 (e no da escada, se o TQS gerar um à parte) e no LDF: se a escada entra como barras ou só como
carga na viga de y = 0, e com que valor.

Conta à mão (D-115): α = atan(17,6/28) = 32,15°; espessura média em projeção = 0,10/cos α + 0,176/2 = 0,1182 +
0,088 = 0,2062 m; peso próprio = 0,2062 × 2,5 = **0,516 tf/m² em projeção**. Lance de 1,20 × 4,48 m: peso próprio total
2,77 tf e acidental 0,30 × 1,20 × 4,48 = 1,61 tf. Com o lance biapoiado, a viga de y = 0 recebe metade: 1,39 tf de
peso próprio e 0,81 tf de acidental, ou seja, 1,15 e 0,67 tf/m nos 1,20 m da largura.

### 5.4 D-215 — Mz diferente de zero

O P6 é muito mais rígido em y do que os outros pilares e fica numa ponta da planta. Com o vento em y (90° e 270°), o
diafragma gira e as bases têm Mz. Constante de torção do P6: J = β·b·t³ = 0,312 × 2,00 × 0,20³ = 4,99·10⁻³ m⁴
(b/t = 10), contra 1,1·10⁻³ m⁴ de um 30 × 30. O P6 deve ter o maior Mz.

Ler o MZ na `FOR0001.Lst` (reação) e o Mz na planta de cargas (ação na fundação). Esperado pela convenção medida no
CT-D1: **Mz da planta = −MZ da listagem**, agora com valor diferente de zero, e o mesmo sinal relativo de Mx e My.

### 5.5 Blocos (opcional)

Se as fundações forem lançadas: as listagens dos blocos do P3 e do P8 (reações nas estacas, bielas, armaduras) e o
`ESFORCOS-ATUANTES`. Esses números servem de referência do TQS para a frente de blocos.

### 5.6 Treliçadas e PavPlus (Piso 3)

No `.GRE` do Piso 3: as barras da L1 (só na direção das vigotas, ou também na transversal, e com que inércia e divisor:
o NERVURA.DAT traz um divisor especial de 200 para a treliçada), as da L2 nas duas direções, e as da L3. No LDF do
Piso 3: o tipo de cada laje, o nome no catálogo (ENCHTRE.DAT e FABNER.DAT vêm junto na pasta) e o peso próprio.
Nos critérios e nas listagens de lajes: como o TQS arma e verifica cada tipo (a frente de lajes usa isso no L.10).

O que se espera, para conferir:
- Treliçada unidirecional: barras de vigota a cada intereixo do catálogo, com a seção T (vigota mais capa) do
  catálogo; na transversal, ou nenhuma barra, ou barras de capa com a rigidez dividida pelo divisor especial.
- Treliçada bidirecional: barras nas duas direções, com as nervuras transversais moldadas no local.
- Peso próprio por m² igual ao do catálogo (volume de concreto da vigota e da capa mais o enchimento). O agente
  calcula depois de ler o nome da peça.
- PavPlus: no TQS é laje nervurada com catálogo próprio (Eng. Rodrigo, 13/11/2026 01h21). Vale o caminho da D-99:
  ler a fôrma no FABNER.DAT da pasta do edifício (nome, capa, altura, intereixo e larguras), conferir a inércia da
  nervura no `.GRE` e o peso próprio pelos vazios. Ela entra no leitor de catálogo (D-96) como mais uma fôrma.
  Oráculo independente, a tabela do fabricante (Manual de Boas Práticas do Sistema PavPlus, Impacto Protensão, 2021,
  tabela 2; cópia só na pasta privada, `privado/REF-LAJES/`), para h = 10 e capa 10 (ht = 20 cm): área da nervura
  750 cm², CG a 13,2 cm da face inferior, nervura com 12,5 / 14 / 15,5 cm (inferior, média, superior), **inércia
  equivalente à de uma maciça de 15,0 cm** e consumo de concreto de uma maciça de 14,1 cm (352 kg/m² de peso próprio).
  Por intereixo de 0,61 m, a inércia esperada da barra de nervura é 0,61 × 0,15³/12 = 1,72·10⁻⁴ m⁴, e o peso próprio da
  região nervurada é 0,352 tf/m². A região maciça sobre o P9 deve virar barras maciças de 20 cm, como o capitel da D-99
  (ver se o TQS aplica os divisores de capitel 1,6 e 6 nela).
- Protensão (se lançada): ler as RPU, as RTE e os cabos (as listagens de lajes protendidas do TQS) para a frente de
  protensão (G13). Não entra na comparação de grelha desta rodada.

### 5.7 Aberturas

Em cada piso, no `.GRE` e no LDF: se a grelha tira os nós e as barras de dentro da abertura, se põe barras de borda
(e com que seção), se tira a carga distribuída e o peso próprio da área da abertura, e como o shaft aparece no
pórtico (que não deve mudar). No P8 do Piso 1, a verificação de punção do TQS deve descontar do perímetro crítico
o trecho que o furo esconde (NBR 6118, seção 19.5, abertura junto ao pilar): o furo de 0,20 fica a 0,30 da face, dentro de 8d. Ler o
perímetro u na listagem de punção do P8 e comparar com o P7 e o P9, que não têm furo.

Conta da punção à mão (laje de 20 cm, d ≈ 0,16 m): contorno C' do P8 a 2d = 0,32 m da face, u = 4 × 0,30 + 2π × 0,32 =
3,21 m. As retas que saem do centro do pilar e tocam os cantos do furo fazem ±atan(0,10/0,45) = ±12,5°. No
trecho reto do C', em x = 0,15 + 0,32 = 0,47 m do centro, elas cortam 2 × 0,47 × tan 12,5° = 0,21 m. Então u ≈ 3,00 m
no P8, contra 3,21 m no P7 e no P9.

## 6. Rodadas extras (opcionais, só se der tempo)

Cada uma é uma cópia do CT-D4 com um único critério de grelha mudado, só reprocessando a grelha do Piso 1:

| Cópia | Muda | Para |
|---|---|---|
| CT-D4b | G13 (plastificação das lajes junto ao pilar) desligado | Ver o que some no `.GRE` do Piso 1 (D-97) |
| CT-D4c | G14 (barras rígidas dentro do pilar) desligado | Idem |
| CT-D4d | G11 (apoio elástico independente da laje no pilar) desligado | "Laje apoia no CG do pilar" (D-94) |
| CT-D4f | Piso 3 com uma viga a mais, 15 × 50 em x = 7,50, de y = 5 a 10, apoiada na viga de y = 5 (entre o P7 e o P8) e na viga de borda de y = 10 (entre o P12 e o P13), sem pilar nas pontas; grelha não linear (flechas) do Piso 3 processada | Flecha da viga apoiada em viga (D-290): ver seção 6.1 |
| CT-D4e | G12 (plastificação das lajes nas vigas) desligado, reprocessando a grelha de um piso com laje maciça apoiada em vigas | Comparar os dois `.GRE`: seções, liberações e nós das barras de laje que chegam às vigas; ver como o TQS aplica o G12 sem nó na face da viga (D-192) |

### 6.1 CT-D4f — qual flecha o TQS compara com o limite (D-290)

A dúvida: numa viga apoiada em outra viga, os apoios também descem. A flecha que vai contra o limite da Tabela 13.3
(ℓ/250) é o deslocamento absoluto da grelha ou o deslocamento relativo à linha que liga os apoios do vão?

O que trazer, além da pasta do edifício:
- na grelha não linear do Piso 3, o deslocamento no meio da viga nova e nos dois apoios dela (y = 5 e y = 10), na
  combinação que o TQS usa para a flecha;
- a flecha que o TQS mostra para essa viga na verificação de flechas (ou na listagem da viga), com o limite usado;
- se houver no critério de flechas (vigas ou grelha) alguma opção "flecha relativa aos apoios" ou parecida, o valor
  dela.

O que se espera, para decidir: se a flecha mostrada for o deslocamento do meio, ela é a absoluta; se for o
deslocamento do meio menos a média dos apoios, é a relativa. O Estructo usa a maior das duas até essa conferência.
