A laje nasce do vazio entre as vigas. Por isso, feche primeiro o contorno com as vigas e lance as lajes depois.

## Lançar

1. {onde:modelagem.laje}. Dê a altura h e, se quiser, a carga permanente.
2. Clique dentro do vazio. O contorno fica destacado.
3. Enter confirma. Clique onde vai o título.

![Vazio reconhecido pelo comando Laje](laje_vazio.png){w=75}

Se o vazio não aparece, o contorno está aberto em algum canto. {cmd:modelagem.conectividade} mostra a viga que não chega.

Para uma laje sem viga em volta, como uma sacada ou uma laje lisa, clique nos vértices do contorno e feche com `C`. {cmd:lajes.bordo} fecha os lados em que não há viga.

## Tipos de laje

![Laje L1 selecionada e as propriedades dela](laje_propriedades.png)

O tipo se escolhe nas propriedades, no grupo **Seção**.

| Tipo | Como se monta |
|---|---|
| Maciça | Só a altura h |
| Nervurada | Escolha a fôrma ou o enchimento e use {cmd:lajes.distribuir_nervuras} |
| Treliçada | Escolha a vigota e o enchimento. O ângulo diz a direção das vigotas |
| Alveolar (edifício pré-moldado) | {cmd:lajes.alveolar}: painel do fabricante, capa e direção |
| Painel π (edifício pré-moldado) | {cmd:lajes.pi}: painel duplo T com capa |

As fôrmas, os enchimentos e as vigotas vêm dos catálogos {cmd:lajes.enchimentos} e {cmd:lajes.catalogo_vigotas}. Cadastre neles os produtos que o escritório usa.

- **Rebaixo** positivo desce a laje, como nos banheiros e sacadas.
- **Patamar** diz que a laje é patamar de escada. Sem essa marca, a laje com boa parte do contorno livre é tratada como balanço e recebe o coeficiente adicional da NBR 6118, item 13.2.4.1.
- **Base elástica** é para laje apoiada no solo: dê o coeficiente do solo ou a tensão admissível.

## Cargas

{onde:lajes.carregamentos} tem duas tabelas: as cargas por área, na laje inteira, e as lineares, para parede sobre a laje.

![Cargas da laje](laje_cargas.png){w=70}

> Exemplo: uma parede de 3,00 m sobre a L1, de (1; 2) a (4; 2), com 0,47 tf/m: **Adicionar parede**, valor 0,47 e, na coluna dos pontos, `1; 2 | 4; 2`. As coordenadas são as da planta, em metros.

## Vínculos entre lajes

{cmd:lajes.vinculacoes} mostra como cada borda se liga à vizinha: apoiada, engastada ou livre. O programa propõe; troque quando o seu caso for outro, por exemplo entre lajes com alturas bem diferentes.

## Aberturas e vazios

- {cmd:modelagem.abertura} fura a laje: clique nos cantos e feche, ou escolha retângulo ou círculo na barra.
- {cmd:lajes.furo_capa} fura só a capa da nervurada, sem cortar nervura.
- O vazio sem laje sai com um X na fôrma. {cmd:lajes.tipo_vazio} dá nome a ele, como fosso do elevador ou shaft.

## Escadas

1. {onde:lajes.escada}. Escolha o tipo e os níveis em que ela nasce e morre.
2. Clique no elemento onde a escada começa. Se for uma viga, o ponto trava no eixo.
3. O botão direito troca para a planta de chegada. Clique no elemento de chegada.
4. Nas escadas que mudam de direção, clique ainda para o lado em que ela parte.

![Tipo e níveis da escada](laje_escada.png){w=50}

Há sete tipos: lisa, plissada, espinha de peixe, com viga lateral e degraus em balanço, em L, em U e helicoidal. A largura, o espelho, o piso e a espessura se acertam nas propriedades.

> Exemplo: do Térreo ao Superior do sobrado são 3,00 m. Com 17 espelhos, cada um tem 300 / 17 = 17,6 cm. Com piso de 28 cm, 2 × 17,65 + 28 = 63,3 cm, dentro da regra usual de 63 a 64 cm.

## Rampas

{onde:lajes.rampa} pede o pé, o topo, o contorno, a espessura e as cargas. Clique nos dois cantos do pé e depois na linha do topo. A rampa se liga ao patamar ou à viga do nível em que chega.

![Dados da rampa](laje_rampa.png){w=50}
