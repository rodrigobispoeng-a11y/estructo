A planta e a vista 3D mostram o mesmo modelo. O que se seleciona numa aparece selecionado na outra.

## Abrir o 3D

{onde:ver.vista3d} abre o modelo ao lado da planta. {cmd:ver.lado_a_lado} muda a divisão da tela: só a planta, planta e 3D, planta e elevação ou as três. Quem trabalha com dois monitores pode usar {cmd:ver.vista3d_janela}.

| Mouse no 3D | O que faz |
|---|---|
| Botão esquerdo arrastado | Gira |
| Botão do meio ou direito arrastado | Desloca |
| Roda | Aproxima no ponto em que está o cursor |
| Clique | Seleciona. Com `Ctrl`, soma à seleção |

O cubo no canto leva às vistas de frente, de lado e de cima.

## A barra do 3D

![Barra da vista 3D](vis_barra.png){w=48}

1. **Vista**: só o pavimento, o pavimento com os vizinhos esmaecidos ou o edifício inteiro.
2. **Visibilidade**: o que aparece.
3. **Estilo**: como as faces são desenhadas.
4. **Corte**: abre o modelo.
5. **Medir**: distâncias, ângulos e inclinações.
6. **Aproveitamento**: pinta os elementos pelo resultado do dimensionamento.
7. **Enquadrar**: ajusta a vista ao que está selecionado ou, sem seleção, ao modelo inteiro.

## Estilos

![Quatro estilos do mesmo modelo; no raio X, as vigas do Superior estão selecionadas](vis_estilos.png)

| Estilo | Tecla | Quando ajuda |
|---|---|---|
| {cmd:ver.exibicao_opaco} | {tecla:ver.exibicao_opaco} | Uso normal |
| {cmd:ver.exibicao_transparente} | {tecla:ver.exibicao_transparente} | Ver o que está atrás |
| {cmd:ver.exibicao_raio_x} | {tecla:ver.exibicao_raio_x} | Destacar o que está selecionado |
| {cmd:ver.exibicao_wireframe} | {tecla:ver.exibicao_wireframe} | Conferir alinhamentos |
| {cmd:ver.exibicao_ligacoes} | {tecla:ver.exibicao_ligacoes} | Chapas e parafusos do aço, consolos do pré-moldado |
| {cmd:ver.exibicao_unifilar} | {tecla:ver.exibicao_unifilar} | Eixos e nós das peças de aço |

## Cortar e isolar

![Corte do edifício e seleção isolada](vis_corte.png)

Em **Corte**, na barra do 3D, escolha a direção do plano. Arraste o plano até onde interessa e tecle Enter. Com ele selecionado, `Delete` apaga. A **caixa de corte** limita o modelo dos seis lados.

{cmd:ver.isolar} deixa na tela só o que está selecionado, ou esconde a seleção. **Mostrar tudo** desfaz.

> Exemplo: para conferir só as vigas e os pilares do Superior, abra a planta, arraste uma caixa sobre ela, tire as lajes da seleção com `Shift` e um clique no título de cada uma, e use {cmd:ver.isolar}, **Isolar a seleção**.

O corte da planta é outro: ele vira desenho. {cmd:ver.cortes} cria o corte pelos dois pontos do alinhamento e mostra no 3D os que já existem.

## O que aparece

![Visibilidade](vis_visibilidade.png){w=60}

- {cmd:ver.visibilidade} liga e desliga os tipos de elemento. Vale até você fechar o programa.
- {cmd:ver.layers} congela e bloqueia por camada.
- {cmd:ver.parametros} guarda um conjunto de visibilidade com nome, gravado no projeto. Já vêm três: Modelagem, Fôrmas e Verificação.

![Modelos de vista](vis_modelos.png){w=75}

## Ver como vai imprimir

{cmd:ver.plotagem}, ou {tecla:ver.plotagem}, mostra a planta de fôrmas com as penas e os textos da impressão. Nesse modo não se edita a estrutura. Repita o comando para voltar.

![Planta do Superior no modo fôrmas](vis_formas.png){w=75}

{cmd:ver.estilos_plotagem} muda a cor e a espessura de cada elemento no papel. {cmd:ver.verificacao} mostra a planta preparada para conferência. {cmd:ver.chamada} marca um trecho e numera o detalhe: clique na ponta da chamada e depois no centro da marca.

## Consultar

- {cmd:ver.distancia}: dois cliques. A barra de estado mostra a distância. Entre o P1 e o P5 do sobrado, 707,1 cm, que é √(5² + 5²) m.
- {cmd:ver.area}: selecione antes os elementos. A janela dá a área em planta e o centro de gravidade de cada um e do conjunto, com **Copiar** para levar à planilha.
- {cmd:ver.inercia}: clique nos vértices de um contorno e tecle Enter. Dois cantos bastam para um retângulo.

![Área e centro de gravidade do P1 e da L1](vis_area.png){w=60}

> Exemplo: para conferir a viga de 15 × 40 cm, chame {cmd:ver.inercia}, digite `0;0` e Enter, `15;40` e Enter, e Enter mais uma vez. A janela mostra Ix = 0,000800 m⁴, igual a b·h³/12 = 0,15 × 0,40³ / 12.
