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
| Opcional: blocos sobre estacas no P3 e no P8 | Referência do TQS para a frente de blocos (D-200 a D-213) | Blocos |

## 2. Lançamento

Igual ao CT-D1 salvo o que está aqui: C30, CA-50, granito, cargas em tf e tf/m², **critérios no padrão** (não mudar
nenhum), peso próprio ligado.

- **Pavimentos:** Fundação (0,00), Piso 1 (3,00) e Piso 2 (6,00, cobertura). Pé-direito 3,00 nos dois.
- **Pilares** em malha de 5 × 3 eixos, x = 0, 5, 10, 15, 20 e y = 0, 5, 10 (vãos de 5,00 m), numerados P1 a P5 em
  y = 0, P6 a P10 em y = 5 e P11 a P15 em y = 10. Todos 30 × 30, da Fundação ao Piso 2, base no padrão, **exceto o P6**,
  que é um pilar-parede de **20 (x) × 200 (y)** centrado em (0; 5), lançado como pilar comum, sem discretizar.
- **Vigas:** só as de borda, 15 × 50, no contorno dos dois pisos (y = 0, y = 10, x = 0, x = 20). Nenhuma viga interna.
- **Piso 1:** laje lisa maciça de 20 cm em todo o painel de 20 × 10 m. Cargas: permanente 0,20 tf/m², acidental
  0,30 tf/m².
- **Piso 2:** laje nervurada em todo o painel, com uma fôrma de **60 × 60** do catálogo do TQS e nervuras a 0° e 90°
  (anotar o nome da fôrma). Capitéis maciços na altura total da laje:
  - P7: 2,20 × 2,20 m centrado no pilar;
  - P8: 1,60 × 1,60 m centrado no pilar;
  - P9: 2,20 × 2,20 m com o centro em (15,30; 5,00), ou seja, deslocado 0,30 m em +x.
  Cargas: permanente 0,20 tf/m², acidental 0,30 tf/m².
- **Escada** reta de um lance, da Fundação ao Piso 1, fora da planta, junto da viga de y = 0: largura 1,20 m, de x = 2,00
  a 3,20, subindo de y = −4,48 (cota 0) até y = 0 (cota 3,00). Espelho 17,6 cm (17 espelhos), piso 28 cm (16 pisos),
  laje de 10 cm. Apoio embaixo no terreno (cota 0, se o TQS pedir) e em cima na viga de y = 0. Carga acidental de
  0,30 tf/m² na escada e nenhuma outra carga.
- **Vento** NBR 6123: V0 = 30 m/s, categoria IV, classe A, S1 = S3 = 1,0, nos ângulos padrão (0°, 90°, 180°, 270°).
  **Desaprumo** ligado.
- **Opcional, se o módulo de fundações estiver à mão:** bloco sobre 4 estacas no P8 e bloco sobre 2 estacas no P3
  (estaca escavada Ø 30 cm, carga admissível 30 tf, espaçamento padrão do TQS). Os outros pilares ficam sem fundação.

## 3. Processamento

1. Processamento global com tudo: grelha dos dois pisos, pórtico espacial (ELU e ELS), vigas, pilares e lajes. Se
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

## 6. Rodadas extras (opcionais, só se der tempo)

Cada uma é uma cópia do CT-D4 com um único critério de grelha mudado, só reprocessando a grelha do Piso 1:

| Cópia | Muda | Para |
|---|---|---|
| CT-D4b | G13 (plastificação das lajes junto ao pilar) desligado | Ver o que some no `.GRE` do Piso 1 (D-97) |
| CT-D4c | G14 (barras rígidas dentro do pilar) desligado | Idem |
| CT-D4d | G11 (apoio elástico independente da laje no pilar) desligado | "Laje apoia no CG do pilar" (D-94) |
