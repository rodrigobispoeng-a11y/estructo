O peso próprio do concreto entra sozinho, pelas medidas do modelo. Todo o resto é você quem lança: revestimento, parede, uso, telhado, água, vento.

As cargas que valem para a laje ou a viga inteira ficam em {cmd:lajes.carregamentos}, explicado no {cap:lajes}. Este capítulo trata das cargas em parte de um elemento, das ações horizontais e da conferência do total.

## Qual comando usar

| O que você tem | Comando |
|---|---|
| Revestimento e uso na laje inteira; parede sobre a viga inteira | {cmd:lajes.carregamentos} |
| Parede apoiada na laje | {cmd:cargas.parede_laje} |
| Parede só num trecho da viga | {cmd:cargas.linear_viga} |
| Arquivo, equipamento ou piso mais pesado num canto da laje | {cmd:cargas.area_regiao} |
| Mais uma carga na laje inteira, sem abrir a tabela | {cmd:cargas.adicional_laje} |
| Pilarete, máquina, gancho | {cmd:modelagem.carga_pontual} |
| Caixa-d'água | {cmd:cargas.reservatorio} |
| Telhado | {cmd:cargas.plano_cobertura} |
| Aterro contra a estrutura | {cmd:cargas.empuxo} |
| Pilar ao alcance de veículos | {cmd:cargas.impacto} |
| Vento | {cmd:projeto.edificio}, aba **Vento** |

Os comandos de carga trabalham na planta aberta. Depois do clique abre a janela com os valores, e o **OK** lança. Na planta, dois cliques no contorno ou no texto da carga abrem a janela de novo para corrigir.

## Parede sobre a laje

{onde:cargas.parede_laje}.

1. Clique nos vértices da parede, no eixo dela, e tecle Enter.
2. Escolha a alvenaria e digite a altura. A carga por metro aparece embaixo.
3. Clique em **OK**.

![Parede de bloco cerâmico de 14 cm com 2,80 m de altura](car_parede.png){w=48}

Para uma parede fora da lista, escolha **Valor digitado** e informe a carga por metro. Em {cmd:cargas.linear_viga} a janela é a mesma: os dois cliques marcam o início e o fim do trecho, sobre a viga.

> Exemplo: bloco cerâmico de 14 cm pesa 2,7 kN/m² de parede, com o revestimento. Com 2,80 m de altura são 2,7 × 2,80 = 7,56 kN/m, ou 7,56 / 9,807 = **0,771 tf/m**. Uma parede de 3,00 m põe 2,31 tf na laje.

## Carga em parte da laje

{onde:cargas.area_regiao}. Clique nos vértices da região, tecle Enter e digite a carga por área. A janela mostra a área desenhada.

Confira a **Natureza**: um arquivo é carga variável. A carga da região se soma à da laje. Se a sala tem 0,15 tf/m² e o arquivo pede 0,40, lance a diferença: 0,25.

![Parede sobre a L1 e arquivo de 2,00 × 1,50 m sobre a L2](car_planta.png){w=72}

## Carga pontual

{onde:modelagem.carga_pontual}. Clique no ponto e preencha as forças e os momentos.

![Carga de 1,5 tf para baixo](car_pontual.png){w=44}

- **FZ** positiva aponta para baixo.
- A carga vai ao pilar que estiver sob o ponto. Sem pilar, vai à viga; sem viga, à laje.
- A próxima carga pontual já abre com os valores da anterior.

## Caixa-d'água

{onde:cargas.reservatorio}. Clique no centro da caixa e escolha o modelo, ou digite capacidade, diâmetro e altura.

![Caixa-d'água de 1.000 L](car_reservatorio.png){w=58}

> Atenção: o comando lança só o peso da água. A base de alvenaria, as vigas de apoio e a própria caixa entram à parte.

## Telhado

{onde:cargas.plano_cobertura}. Clique em dois cantos opostos da projeção do telhado e escolha a composição. Sobre laje, a carga fica na laje. Fora de laje, vai às vigas e aos pilares mais próximos.

> Exemplo: telha cerâmica com estrutura de madeira pesa 0,70 kN/m² em planta, ou 0,071 tf/m². Num telhado de 10 × 5 m são 50 × 0,071 = 3,6 tf.

## Casos de carga

Toda carga pertence a um caso. Os dois de fábrica, **Permanente** e **Variável**, bastam para a maioria dos edifícios. {onde:cargas.casos} cria outros.

![Casos de carga, com um caso novo](car_casos.png)

Um caso novo é útil quando a carga pode agir sozinha ou pede outro ψ: o depósito num edifício de escritórios, a ponte rolante, o palco. Dê o nome, escolha a natureza e, se for variável, a linha da Tabela 11.2 da NBR 6118 que dá o ψ. Depois, escolha o caso na janela da carga.

As combinações são montadas pelo programa no processamento. Não é preciso digitá-las.

## Vento

O vento fica em {onde:projeto.edificio}, na aba **Vento**.

![Vento do sobrado, com o Ca calculado](car_vento.png)

1. Clique no mapa, no local da obra, e em **Usar a sugestão**. Ou digite V0 direto.
2. Informe S1, a categoria de rugosidade, a classe e S3.
3. Confira os ângulos na tabela. Os quatro de fábrica são as duas direções do edifício, nos dois sentidos.
4. Clique em **Calcular Ca**. O coeficiente de arrasto sai das medidas do edifício e aparece com a conta embaixo da tabela.
5. Clique em **OK**.

> Atenção: sem V0 o edifício é calculado **sem vento**. O programa avisa nos resultados dos pilares e das fundações, mas não impede você de seguir.

Cada ângulo vira dois casos, com a força deslocada para um lado e para o outro pela **Excentricidade**.

> Exemplo: sobrado em V0 = 35 m/s, terreno plano (S1 = 1), categoria III, classe A, S3 = 1. O vento a 90° bate na face de 10,20 m, com 6,00 m de altura.
>
> O programa toma S2 no meio de cada andar, e abaixo de 5 m vale o valor de 5 m: 0,94 × (5 / 10)^0,10 = 0,877. A velocidade é 35 × 0,877 = 30,7 m/s, e a pressão, 0,613 × 30,7² / 1000 = 0,578 kN/m². Com Ca = 1,17, cada andar de 3 m recebe 1,17 × 0,578 × 10,20 × 3,00 = 20,7 kN = 2,11 tf. São dois andares: **4,22 tf** no total. É o que a {cmd:analise.estabilidade} mostra ({cap:analise}).

## Desaprumo

O programa calcula o desaprumo pela altura do edifício e mostra, nos avisos do cálculo, o ângulo e o momento que ele causa. No sobrado, com 7 m da fundação ao topo, θ1 = 1 / (100 × √7) = 0,0038 rad.

> Atenção: de fábrica, o desaprumo **só é informado** e não entra nos esforços. Para aplicá-lo, abra {cmd:projeto.criterios}, busque «desaprumo» e ponha 1 em **Desaprumo: aplicar no pórtico**. O programa então compara com o vento, como pede a NBR 6118 (11.3.3.4.1). Num edifício sem vento lançado, ligue sempre.

## Empuxo do aterro

{onde:cargas.empuxo}. É para o subsolo ou o meio-pavimento em que o terreno empurra os pilares. Trabalhe na planta do **topo** do aterro.

1. Clique no início e no fim da linha. O aterro fica à esquerda de quem vai do primeiro ao segundo ponto.
2. Escolha a planta da base.
3. Digite as pressões no topo e na base. O corte mostra o diagrama.

![Aterro entre o Térreo e o Superior](car_empuxo.png)

> Exemplo: aterro de 3,00 m, solo de 1,8 tf/m³, K0 = 0,5 e 0,5 tf/m² de sobrecarga na rua. O solo dá zero no topo e 0,5 × 1,8 × 3,00 = **2,7 tf/m²** na base. A sobrecarga dá 0,5 × 0,5 = **0,25 tf/m²**, igual no topo e na base, na coluna **Acidental**.
>
> Por metro de parede são 2,7 × 3,00 / 2 + 0,25 × 3,00 = 4,8 tf. Um pilar no meio, com 5,00 m de influência, recebe 24 tf na horizontal. O número assusta, e é por isso que vale conferir: empuxo mal lançado derruba o dimensionamento dos pilares.

Os coeficientes de empuxo são decisão sua, com o projeto geotécnico. Estrutura que não pode se mover trabalha em repouso (K0), não no estado ativo.

## Impacto de veículo

{onde:cargas.impacto}. Clique no pilar e informe a proteção, a distância à via e a direção do tráfego. As forças são as da Tabela 14 da NBR 6120, aplicadas a 1,0 m do piso, e caem até zero a 10 m da via.

![Impacto em pilar sem proteção, junto da via](car_impacto.png){w=52}

A ação é excepcional: entra só nas combinações últimas excepcionais, com coeficientes menores.

## Conferir o total

{onde:cargas.ler} soma tudo o que está lançado, por planta e por natureza. Em **Parcelas de** você escolhe a planta e vê de onde vem cada número.

![Somatório das cargas do sobrado](car_somatorio.png)

> Exemplo: no Térreo só há vigas, pilares e paredes. As paredes são 35 m × 0,50 = **17,50 tf**, o valor da coluna permanente adicional. No Superior, somam-se 47 m² de laje, fora das vigas, × 0,10 = 4,70 tf: 22,20. Se a sua conta e a tabela diferem em mais de 2 %, procure uma carga esquecida ou lançada duas vezes.

Faça essa conferência antes de processar. Leva um minuto, e carga errada é o erro que mais custa depois.
