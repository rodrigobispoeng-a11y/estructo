O que é estrutura nasce dos comandos de pilar, viga e laje. Este capítulo trata do resto da planta: eixos, cotas, textos, hachuras e furos.

## Eixos

Com os pilares lançados, {onde:desenho.eixos_pilares} faz os eixos e as cotas entre eles de uma vez.

![Eixos pelos pilares](des_eixos_pilares.png){w=48}

- **Rótulo** é o nome do primeiro eixo em cada direção. Os outros seguem a ordem.
- **Distância máxima**: o pilar que ficar mais longe que isso de um eixo ganha um eixo próprio.
- **Todas as plantas do edifício** repete os eixos em todos os pavimentos.

![Sobrado com os eixos 1 a 3 e A e B](des_eixos.png){w=75}

Sem pilares ainda, {onde:desenho.malha_eixos} cria a malha pelos espaçamentos.

> Exemplo: para eixos em 0, 5 e 10 m numa direção e 0 e 5 m na outra, digite `2*500` em X e `500` em Y. Vãos diferentes vão separados por espaço: `3*500 450` são três vãos de 5,00 m e um de 4,50 m.

{cmd:desenho.eixo_horizontal}, {cmd:desenho.eixo_vertical} e {cmd:desenho.eixo} põem um eixo avulso com dois cliques. Na malha, um `Ctrl+Z` desfaz tudo.

## Cotas

{cmd:desenho.cotar_automaticamente} cota a planta de fôrmas: faces dos pilares, eixos, totais e aberturas. Ele pergunta se é só esta planta ou todas. Repetir o comando depois de uma mudança atualiza as cotas e respeita as que você editou ou apagou.

Para cotar à mão:

| Comando | Cliques |
|---|---|
| {cmd:desenho.cota_linear} | Dois pontos e o lugar da linha. Acima ou abaixo sai horizontal; ao lado, vertical |
| {cmd:desenho.cota_alinhada} | Dois pontos e o lugar da linha, paralela a eles |
| {cmd:desenho.cota_continua} | Continua a última cota feita: cada clique emenda mais uma. Sem cota anterior, começa como a linear. Enter conclui |
| {cmd:desenho.cota_angular} | O vértice, um ponto em cada lado e o lugar do arco |
| {cmd:desenho.cota_raio}, {cmd:desenho.cota_diametro} | O centro e um ponto do círculo |
| {cmd:desenho.cota_arco} | Início, meio e fim do arco, e o lugar da cota |

Com {cmd:desenho.cota_parametrica} ligada, a cota feita num vértice de pilar ou viga fica presa a ele: se o pilar muda de seção ou de lugar, a cota acompanha. O cadeado ao lado do número mostra que ela está presa.

{cmd:desenho.estilo_cota} muda o símbolo da ponta, o texto e as casas decimais. Os tamanhos são em milímetros no papel, então não mudam com a escala.

![Estilo de cota](des_estilo_cota.png){w=75}

## Textos e símbolos

![Planta com tag inteligente, nota, nível, inclinação, nuvem de revisão e título](des_anotacoes.png){w=80}

| Comando | Como se usa |
|---|---|
| {cmd:desenho.texto} | Clique no lugar e digite ali mesmo. Enter conclui; `Shift+Enter` muda de linha |
| {cmd:desenho.nota} | Como o texto, dentro de uma caixa |
| {cmd:desenho.tag_inteligente} | Clique no elemento e depois onde vai o texto. O nome e a seção saem sozinhos e se atualizam com ele |
| {cmd:desenho.chamada} e {cmd:desenho.tag} | A janela pede o texto. Depois, a ponta da seta e o lugar do texto |
| {cmd:desenho.nivel} e {cmd:desenho.nivel_vista} | Um clique. O valor é o do pavimento |
| {cmd:desenho.inclinacao} | O começo e o fim da seta, que aponta para a descida. A janela pede a inclinação |
| {cmd:desenho.nuvem} | Dois cantos e o número da revisão |
| {cmd:desenho.titulo_planta} | Um clique. Marcado **Em todos os pavimentos**, o título vai a todas as plantas |
| {cmd:desenho.titulo_automatico} | Põe o título em todas as plantas sem perguntar |

No título, `{PAVIMENTO}` vira o nome de cada pavimento, `{nivel}` a cota do piso e `{escala}` a escala da vista.

{cmd:desenho.estilos_anotacao} guarda a altura, a fonte e a cor das tags, dos textos com chamada, das notas e do título da planta. Mudar um estilo muda tudo o que já foi desenhado com ele.

![Estilos de anotação](des_estilos.png){w=75}

## Linhas de construção

{cmd:desenho.linha}, {cmd:desenho.polilinha}, {cmd:desenho.retangulo}, {cmd:desenho.poligono}, {cmd:desenho.circulo}, {cmd:desenho.arco} e {cmd:desenho.elipse} desenham apoios para o lançamento.

> Atenção: essas linhas são **provisórias**. Elas servem para a captura e somem quando você muda o zoom ou termina o comando seguinte. Não saem na impressão.

> Exemplo: um pilar fica a 3,00 m do P1 e a 4,00 m do P2, medidos na diagonal. Chame {cmd:desenho.circulo}, clique no centro do P1, afaste o mouse, digite `300` e Enter. Repita com centro no P2 e `400`. Chame {cmd:modelagem.pilar} e clique onde os dois círculos se cruzam: a captura mostra **Interseção**. Como P1 e P2 distam 5,00 m, o cruzamento fica em (1,80; 2,40), o que se confere pelo triângulo 3-4-5.

## Hachuras

{cmd:desenho.hachura_retangulo} pede dois cantos; {cmd:desenho.hachura}, os vértices do contorno. Os dois passam a planta para o modo fôrmas. A janela abre quando o contorno fecha.

![Padrão, cor e fundo da hachura](des_hachura.png){w=62}

**Gravar como** guarda o padrão com um nome, e ele fica em **Minhas hachuras** para os próximos desenhos.

## Detalhes típicos

{cmd:desenho.detalhes_tipicos} é a biblioteca do escritório: impermeabilização, arranque, junta, o que se repete de obra em obra. Ligue antes o modo fôrmas, `Ctrl+P`: fora dele o comando não abre.

1. Crie uma categoria em **Nova**.
2. Dê um nome e cadastre com **Importar DXF**, ou selecione o desenho na planta e use **Da seleção na planta**.
3. Para usar, escolha o detalhe, clique em **Inserir na planta** e depois no lugar.

## Furos e shafts

Os comandos de Instalações aparecem quando a frente **Instalações** está ligada em {cmd:projeto.funcionalidades}. Se você chamar o comando pela busca com ela desligada, o programa oferece ligar.

{onde:modelagem.furos} tem três opções:

- **Shaft**: abertura grande na laje. Escolha a forma na barra da planta e clique nos pontos, dentro de uma laje só.
- **Furo em laje**: passagem de tubo, do mesmo jeito.
- **Furo em viga**: clique na viga, no centro do furo. A janela pede as medidas.

![Furo de 20 × 10 cm na V1](des_furo_viga.png){w=42}

> Exemplo: um tubo de ar-condicionado atravessa a V1, de 15 × 40 cm, no meio do primeiro vão. Clique em {cmd:modelagem.furos} e escolha **Furo em viga**. Clique no meio do vão entre o P1 e o P2. Dê largura 20, altura 10 e, a partir do topo, H = 15. Abaixo do furo sobram 40 − 15 − 10 = 15 cm de concreto. Na planta sai «Furo 20×10 H15». Se as medidas não couberem na viga, a janela avisa antes de aceitar.

{cmd:modelagem.interferencias} lista os shafts e furos de laje que caíram sobre um pilar ou uma viga, em todas as plantas.
