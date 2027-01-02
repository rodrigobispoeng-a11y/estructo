A viga é lançada pelos pontos do eixo. Uma viga contínua é lançada inteira, de ponta a ponta, e os vãos saem sozinhos dos apoios que ela encontra.

## Lançar

1. {onde:modelagem.viga}.
2. Dê a seção b × h e escolha a referência.
3. Clique no início e no fim. Pontos no meio fazem uma viga que muda de direção.
4. Enter ou o botão direito lança.

![Vigas do pavimento, com título e seção](viga_lancadas.png){w=75}

| Opção | O que é |
|---|---|
| DFS | Desnível do topo em relação ao pavimento. **Positivo para baixo**: uma viga 30 cm acima do nível tem DFS −30 |
| Referência | Onde passa a linha dos cliques: eixo, face inferior ou face superior, na planta. `F2` troca |
| Carga linear permanente | Carga já lançada com a viga, como uma parede |
| Captura no pilar | Em que ponto do pilar a viga trava: no vértice (padrão), no meio da face ou em nenhum. Desligue para lançar de centro a centro |

Para alinhar a viga com a face da parede, use a referência pela face. {cmd:vigas.inserir_face_inferior} e {cmd:vigas.inserir_face_superior} já começam assim. Se a viga ficou com a face fora do lugar, {cmd:vigas.ajustar_face} a leva até a face do pilar ou de outra viga.

## Apoios e cruzamentos

A viga se apoia nos pilares por onde passa. Onde duas vigas se cruzam sem pilar, uma apoia a outra. O programa escolhe, e você confere e muda em {onde:vigas.cruzamentos}.

- {cmd:vigas.articular}: clique perto da ponta e ela alterna entre engastada e articulada.
- {cmd:vigas.articular_trecho} libera parte da restrição numa ponta: 0 é articulado, 1 é engastado.
- {cmd:vigas.viga_viga} e {cmd:vigas.ligacao_pilar} levam a ponta até o apoio quando ela ficou curta.

> Exemplo: uma viga secundária curta que chega numa viga de fachada transmite torção a ela. Se essa torção não é necessária ao equilíbrio, articule a ponta da secundária com {cmd:vigas.articular} e processe de novo. A NBR 6118 trata da torção de compatibilidade no item 17.5.1.2.

## Cargas

Selecione a viga e abra {cmd:lajes.carregamentos}. O peso próprio já está no modelo.

![Carga de parede na viga V1](viga_cargas.png){w=70}

O botão **Parede…** calcula a carga pelo tipo da parede e pela altura. **Da biblioteca…** usa a tabela de cargas do escritório, que se edita em {cmd:projeto.tabela_cargas}.

> Exemplo: parede de 0,18 tf/m² com 2,60 m de altura dá 0,18 × 2,60 = 0,47 tf/m. O botão **Parede…** faz essa conta com o peso da parede que você escolher.

## Seção que varia e vigas inclinadas

- Clique no **título** da viga para selecionar a viga inteira e na **face** de um vão para selecionar só aquele vão. Com o vão selecionado, a seção que você mudar vale só nele.
- **DFS no fim**, nas propriedades, deixa a viga inclinada: o DFS vale no início e este vale no fim.

## Furos

{onde:vigas.furos}: clique na viga, no centro do furo, e dê as medidas. O furo sai na planta, na elevação da viga e na verificação. Para testar um furo antes de lançar, use a calculadora de furo em viga, no {cap:calculadoras}.

## Modificar

| Para | Use |
|---|---|
| Partir uma viga em duas | {cmd:vigas.dividir} |
| Juntar duas vigas em linha | {cmd:vigas.unir} |
| Alinhar vigas quase retas com os eixos | {cmd:vigas.retificar} |
| Trocar o lado do título | {cmd:vigas.inverter} |
| Mudar o comprimento | Selecione a viga e clique na medida que aparece embaixo dela |

![Viga V1 selecionada, com o comprimento para editar](viga_propriedades.png)
