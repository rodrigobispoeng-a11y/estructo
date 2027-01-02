A tela tem sempre a mesma organização: comandos em cima, desenho no meio, propriedades à direita e a linha de comando embaixo.

![As partes da tela, com a planta e o 3D do sobrado](tela_partes.png)

| Nº | Parte | Para que serve |
|---|---|---|
| 1 | Barra do alto | Menu Arquivo, nome da obra, versão, salvar, desfazer, refazer, busca e o botão Processar |
| 2 | Etapas | As fases do projeto. `Ctrl+1` a `Ctrl+9` e `Ctrl+0` trocam de etapa |
| 3 | Ribbon | As abas e os botões da etapa escolhida |
| 4 | Linha de contexto | Pavimento de trabalho, Selecionar, Medir, Corte e o campo de distância |
| 5 | Edifícios e Itens da pasta | A árvore do projeto, recolhida na lateral enquanto você modela |
| 6 | Planta | Onde se lança e edita a estrutura |
| 7 | Vista 3D | O mesmo modelo em três dimensões, sempre atualizado |
| 8 | Propriedades | Os dados do que está selecionado |
| 9 | Barra da planta | Escala dos textos, pavimentos vizinhos, o que exibir, aproveitamento e enquadrar |
| 10 | Linha de comando e estado | Comando digitado, dica do passo atual, coordenadas, capturas e avisos |

## Início e modelador

Ao abrir um projeto você está na aba **Início**, que mostra a árvore dos edifícios e uma prévia do item escolhido, só para ver. Dois cliques num pavimento da árvore abrem a aba **Modelador**, com a planta e o 3D lado a lado. Dá para manter várias abas abertas; o X fecha cada uma.

No modelador, dois cliques no vazio da planta alternam entre só a planta e a planta com o 3D. Para outros arranjos, use {cmd:ver.lado_a_lado}.

## Ribbon

Cada etapa tem as suas abas, e cada aba tem os botões em grupos.

![Barra do alto, etapas, abas e botões da etapa Modelo](tela_ribbon.png)

- Pare o mouse sobre um botão para ver o nome, o atalho e o que ele faz.
- A engrenagem no canto de um grupo abre os critérios ligados àqueles comandos.
- Ao escolher Pilar, Viga ou Laje, aparece a aba **Modificar | Colocar**, com as formas de lançar aquele elemento. Ela sai quando o comando termina.
- Com um elemento selecionado, aparece a aba **Modificar** dele.
- `Ctrl+F1` recolhe o ribbon e `F11` dá a área máxima ao desenho. Com o cursor na planta, o `F11` afasta a vista; use então {onde:ver.area_maxima}.

## Achar um comando

Há três jeitos, do mais rápido ao mais completo:

1. **Linha de comando**, embaixo à esquerda: digite a abreviatura no campo e Enter, como `CO` para copiar ou `LA` para laje. Com o cursor na planta, `P`, `V` e `L` nem pedem Enter: começam o pilar, a viga e a linha na hora. A lista completa está no {cap:atalhos}.
2. **Busca** do alto (`Ctrl+F`): digite parte do nome e Enter. Ela acha comandos, critérios e pavimentos, e também entende o nome em inglês usado nos programas de CAD, como Mirror ou Stretch.
3. **Ajuda** (`F1`): com o mouse sobre um botão, abre direto na explicação dele. O botão «Ver no manual» leva ao capítulo do comando.

![Ajuda dos comandos, aberta com F1](tela_ajuda.png){w=80}

## Propriedades

Selecione um ou mais elementos e os dados deles aparecem à direita, em grupos que se recolhem. Mude os valores e clique em **Aplicar**; nada muda no modelo antes disso.

- O rótulo do campo alterado fica em âmbar até você aplicar.
- Com vários elementos do mesmo tipo, o que você mudar vale para todos. Com tipos diferentes, aparecem só os campos que todos têm.
- O campo «Buscar propriedade…» acha um dado pelo nome.
- O ícone de informação ao lado de um campo explica o que ele faz, às vezes com figura.
- Os botões do alto copiam as propriedades de um elemento para outros e guardam conjuntos com nome.

## Linha de comando e barra de estado

![Linha de comando, coordenadas, unidades, capturas e avisos](tela_comando.png)

- A **dica** ao lado do campo diz o que o comando espera agora. É o melhor lugar para olhar quando você não sabe o próximo clique.
- **X, Y e Z** mostram a posição do cursor.
- Os ícones de **Capturas** ligam e desligam cada modo com um clique. O {cap:planta} explica todos.
- Os dois números da direita contam os erros e os avisos do edifício. Clique neles para ver a lista.

## Aparência e preferências

{cmd:programa.configuracoes}, no menu Arquivo, guarda o que é deste computador e não do projeto: tema claro ou escuro, tamanho do texto, unidades dos projetos novos, salvamento automático, pastas e atalhos. Cada atalho pode ser trocado na aba **Atalhos**, e o programa avisa quando a tecla já tem dono.
