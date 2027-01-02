Este capítulo vale para todos os elementos: como andar pela planta, acertar pontos, selecionar e modificar.

## Navegar

| Para | Faça |
|---|---|
| Aproximar e afastar | Gire a roda do mouse. O ponto sob o cursor fica parado |
| Arrastar a vista | Segure o botão do meio |
| Ver o pavimento inteiro | Dois cliques com o botão do meio, ou **Enquadrar** |
| Aproximar uma região | `F8` e dois cantos da janela |
| Voltar à vista anterior | `Ctrl+F8` |
| Mudar de pavimento | Lista da linha de contexto, ou as setas ao lado dela |

Esses comandos funcionam no meio de outro. Você pode começar uma viga, aproximar a outra ponta e continuar.

![Barra da planta](tela_planta_barra.png){w=75}

Na barra da planta, a **escala** muda só o tamanho dos textos e símbolos. **Vizinhos** mostra esmaecidos os pavimentos de baixo ou de cima, e **Exibir** liga a grade, as hachuras e as cargas. **Aproveitamento** pinta os elementos pelo resultado do último processamento.

## Acertar o ponto: capturas

Ao passar o cursor perto de um ponto notável, aparece o marcador dele e o clique vai exatamente para lá.

![Modos de captura](planta_capturas.png){w=42}

Os modos mais usados são **Extremidade**, **Interseção**, **Perpendicular** e **No eixo**. Ligue os que você usa e deixe os outros desligados, porque muitos modos juntos disputam o mesmo clique. O clique num ícone da barra de estado liga ou desliga; {cmd:modelo.capturas} abre a lista.

`F10` liga o **ortogonal**, que só deixa andar em 0° e 90°. Para uma planta inclinada, ligue o **Sistema local** na barra da planta e dê o ângulo: o ortogonal passa a seguir esse eixo.

## Digitar medidas

Comece a digitar com o cursor na planta. O texto aparece junto ao ponteiro e Enter confirma.

| Digite | O que acontece |
|---|---|
| `350` | Anda 3,50 m na direção do cursor, a partir do último ponto |
| `200;150` | Anda 2,00 m em x e 1,50 m em y a partir do último ponto. Sem ponto anterior, conta da origem |
| `#200;150` | Vai à coordenada x = 2,00 e y = 1,50 da planta |
| `400<30` | Anda 4,00 m na direção de 30° |

As medidas são em centímetros. Para trabalhar em outra unidade, mude «Distância digitada e coordenada no modelador» em {cmd:projeto.unidades}.

> Atenção: para uma fração de centímetro, use o ponto: `12.5`. Sem ponto e vírgula, a vírgula separa x e y como nos programas de CAD, e `3,5` quer dizer 3 cm em x e 5 cm em y.

Às vezes a medida conta de um ponto que não faz parte do desenho. Com o comando ativo, tecle `A` e clique nesse ponto de referência: a próxima medida sai dele.

> Exemplo: para lançar uma viga paralela à V1, 1,20 m acima dela, comece o comando Viga, tecle `A` e clique no início da V1. Digite `0;120` e Enter: a viga nova começa ali. Ligue o ortogonal com `F10`, aponte para a direita, digite o comprimento e tecle Enter.

Enquanto o comando espera pontos, `U` desfaz o último, `C` fecha o contorno, Enter ou o botão direito conclui e `Esc` cancela.

## Selecionar

- Clique num elemento. `Ctrl` ou `Shift` com o clique somam outro.
- A laje se seleciona pelo **título**, o nome dela na planta. O meio da laje fica livre para você clicar no que está em volta.
- Arraste da **esquerda para a direita**: pega só o que está inteiro dentro da caixa.
- Arraste da **direita para a esquerda**: pega tudo o que a caixa tocar.
- {cmd:editar.semelhantes} pega os pilares, as vigas ou as lajes do mesmo tipo e seção.
- {cmd:editar.filtro} limita a seleção a um tipo. Os botões ao lado, como {cmd:editar.filtro_vigas}, fazem isso com um clique. Se de repente nada se deixa selecionar, veja se há um filtro ligado.

O que você seleciona na planta aparece selecionado no 3D e na árvore, e o contrário também.

## Modificar

Os comandos ficam em Modelo › Modelo › Modificar e funcionam de dois jeitos: selecione e chame o comando, ou chame e depois selecione.

| Comando | Como se usa |
|---|---|
| {cmd:editar.mover} {tecla:editar.mover} | O elemento acompanha o mouse. Clique no lugar novo ou digite o deslocamento |
| {cmd:editar.copiar} {tecla:editar.copiar} | Clique no ponto base. Depois `Ctrl+V` cola quantas vezes quiser |
| {cmd:editar.espelhar} | Clique nos dois pontos do eixo de simetria |
| {cmd:editar.rodar} | Clique no centro, na direção atual e na nova |
| {cmd:editar.estender} {tecla:editar.estender} | Selecione com a caixa da direita para a esquerda. Os vértices dentro dela andam, os de fora ficam |
| {cmd:editar.converter} | Repete em linha ou em malha, com valores digitados |
| {cmd:editar.copiar_pavimentos} | Leva os elementos escolhidos a outros pavimentos, na mesma posição |

Os elementos selecionados mostram quadrados nos vértices. Arraste um quadrado para mudar a forma e o losango para mudar o título de lugar.

## Copiar uma planta

Quando o pavimento novo é parecido com outro pronto, não lance de novo. {onde:modelagem.copiar_planta} leva vigas, lajes, aberturas, textos e o que mais você marcar, nas mesmas coordenadas.

![Janela Copiar planta](planta_copiar.png){w=45}

Os pilares não aparecem na lista porque não se copiam: um pilar é um elemento só, da planta em que nasce à planta em que morre.

> Atenção: as cargas vão junto com as vigas e lajes. Confira as cargas da planta nova, principalmente na cobertura.

## Arquitetura de fundo

{onde:modelagem.referencia} põe um DXF da arquitetura atrás da planta. Ele fica ligado ao arquivo e serve para as capturas. {cmd:modelo.referencias_visiveis} esconde e mostra o fundo em todas as plantas. Se a arquitetura usa outra origem, acerte em {cmd:modelo.transformacao_global}.

## Conferir antes de processar

{onde:modelagem.consistencia} procura os problemas da planta. Erro impede o processamento; aviso é só para conferir. Os mais comuns:

| Mensagem | O que costuma ser |
|---|---|
| Viga solta | Nenhuma das duas pontas chega a um pilar ou a outra viga. Use {cmd:vigas.viga_viga} ou {cmd:vigas.ligacao_pilar} |
| Vigas com nós quase coincidentes | Duas pontas a poucos centímetros uma da outra. Acerte com a captura ligada |
| Vigas no mesmo alinhamento | Uma viga lançada em cima da outra. Apague uma |
| Laje sem apoio | O contorno não encosta em viga nem em pilar |
| Pilar sem apoio | O pilar nasce num nível em que não há nada embaixo dele |

Dois cliques na ocorrência levam ao lugar do problema. {cmd:modelagem.central} reúne as ocorrências do edifício inteiro.
