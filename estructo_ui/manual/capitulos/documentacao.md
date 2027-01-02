Este capítulo leva o edifício processado até as pranchas em PDF e DXF. O caminho tem três passos: gerar as folhas, conferir e emitir.

## Gerar as folhas

1. Processe o edifício (`F5`) e confira os detalhes ({cap:armaduras}).
2. {onde:documentacao.gerar_detalhamento}.
3. Marque as etapas e os pavimentos e clique em **Gerar**.

![Gerar detalhamento com todas as etapas](doc_gerar.png){w=65}

Cada desenho vai para a folha do seu assunto e pavimento. O que não cabe continua numa folha nova. Uma etapa que não existe no edifício, como a protensão no sobrado, não gera nada.

> Exemplo: com tudo marcado, o sobrado dá **15 folhas**: uma de perspectivas, uma de locação, uma de sapatas, uma de pilares, duas do Térreo (fôrmas e vigas), quatro do Superior, quatro da Cobertura (fôrmas, vigas, lajes positivas e lajes negativas) e uma de cortes. 1 + 1 + 1 + 1 + 2 + 4 + 4 + 1 = 15.

> Nota: as perspectivas são a etapa mais demorada. Deixe-as para a última rodada.

Pode gerar de novo quantas vezes precisar. Os desenhos novos entram, as folhas que ficaram para trás são atualizadas, e o detalhe editado à mão não é refeito.

## Conferir e arrumar a folha

Dê dois cliques na folha, na lista de emissão ou na árvore do projeto.

![Folha das vigas do Superior](doc_folha_vigas.png){w=85}

Arraste um desenho para mudá-lo de lugar. Dois cliques nele abrem o detalhe no editor, e o que você mudar lá aparece aqui. O botão direito traz a escala e a exclusão.

| Para | Use |
|---|---|
| Trazer detalhes de um pavimento | **Puxar detalhes…** |
| Colocar tudo o que ainda não está em folha | **Montar automaticamente** |
| Arrumar depois de excluir ou mover | **Redistribuir** |
| Mudar a distância entre os desenhos | **Espaçamentos** |
| Ampliar um trecho | **Chamada de detalhe**: dois cliques marcam a região, e a ampliação entra na folha |
| Pôr um detalhe da biblioteca | **Adicionar detalhe típico** |

**Sair** pergunta se salva. A folha salva passa de «Em edição» para «Aguardando emissão».

Se o modelo mudar depois, aparece uma faixa no alto da folha com o que mudou e o botão **Atualizar folha**.

Para uma folha fora do padrão, use {cmd:documentacao.criar_folha}: escolha conteúdo, planta, formato e título. Ela nasce vazia, e você traz os desenhos com **Puxar detalhes…**.

![Folha das perspectivas](doc_folha_perspectivas.png){w=85}

As cores, as sombras e a posição do sol das perspectivas ficam em {cmd:documentacao.estilo_perspectivas}.

## A lista de emissão

{onde:documentacao.lista_emissao} mostra todas as folhas do edifício, com o estado de cada uma.

![Lista de emissão do sobrado](doc_lista.png)

O código sai sozinho. Em `008-SCO-PE-ARM-VIG-SUP-R00`, 008 é o número da folha, SCO é estrutura de concreto, PE é a fase (projeto executivo), ARM-VIG-SUP é armadura das vigas do Superior, e R00 é a revisão.

| Status | O que quer dizer |
|---|---|
| Em edição | Gerada e ainda não conferida |
| Aguardando emissão | Salva, pronta para sair |
| Emitida | Já saiu, e nada mudou depois |
| Atualizar detalhamento, em vermelho | Já saiu, e o projeto mudou depois |

A **Fase** muda a prancha. Antes de «Liberado para obra», a folha sai com uma tarja dizendo que o projeto não está liberado para execução. Escolha as folhas com `Ctrl` ou `Shift`, selecione a fase embaixo e clique em **Trocar fase**.

Se você incluiu folhas fora de ordem, **Numerar pela sequência do projeto** refaz a numeração.

> Atenção: renumerar muda o código das folhas que já foram entregues. Depois da primeira emissão, prefira não fazer isso.

## Emitir

1. {onde:documentacao.exportar}.
2. Confira as folhas marcadas. As que não mudaram desde a última emissão vêm desmarcadas.
3. Escolha os formatos e a pasta e clique em **Emitir**.

![Emitir as folhas](doc_emitir.png){w=75}

O aviso amarelo no alto lembra que há grupos ainda não conferidos nos relatórios. Ele não impede a emissão. Para tirá-lo, use **Marcar o grupo como conferido** no relatório ({cap:dimensionamento}).

> Exemplo: as 15 folhas do sobrado em PDF e DXF dão **30 arquivos**, numa pasta com a data da emissão. As perspectivas levam junto as imagens que o DXF usa.

### Revisões

A primeira emissão é a R00. Quando algo muda depois:

1. A folha fica em vermelho na lista, com o status «Atualizar detalhamento».
2. Selecione-a e clique no botão **Atualizar detalhamento**, embaixo. O programa cria a R01 e escreve o que mudou, por exemplo «Alterado detalhamento da viga V4».
3. Emita de novo. A descrição entra na tabela do carimbo, e uma nuvem marca os detalhes alterados.

O botão ao lado, **Atualizar folhas**, faz outra coisa: refaz os desenhos que ficaram para trás, sem criar revisão. Use-o quando a coluna **Desenho** trouxer o sinal ⚠.

**Emitir sem gerar revisão** serve só para reimprimir uma folha que não mudou.

## Planta de cargas

{onde:documentacao.planta_cargas} monta a tabela de reações nos pilares e a coloca na prancha de locação. É o que o projetista das fundações pede.

Escolha os casos na coluna **Sel** e as componentes, de Fx a Mz. Para mandar só o que a NBR 6122 usa, marque **ABNT NBR 6122** no alto. **Gerar tabela** termina.

## Levar os desenhos e a memória

- {cmd:documentacao.planta_dxf} grava em DXF a planta do pavimento atual, como sai nas fôrmas. É o arquivo para mandar à arquitetura no meio do projeto.
- {cmd:documentacao.gerar_viewer} grava um arquivo que abre no navegador, com o 3D e as folhas. O {cap:bim} explica.
- A memória de cálculo sai de {onde:analise.relatorios}, no botão **Relatório completo em PDF…**. Ele traz capa, sumário, as páginas dos elementos e as ocorrências. {cmd:documentacao.memorial}, nesta aba, ainda está em construção.

## Anotações

{cmd:documentacao.anotacoes} guarda as pendências do projeto: dúvida, autor, data, elemento e status. Use para o que não pode ficar só na memória, como «confirmar com a arquitetura o nível do banheiro».

## Padrões do escritório

Faça uma vez e use em todos os projetos:

- {cmd:documentacao.nomenclatura_folhas}: o nome de cada tipo de folha e os formatos preferidos. Com «A2, A1», a folha nova nasce em A2 e só vai para A1 se o desenho não couber.
- {cmd:documentacao.criterios_pranchas}: margens, espaçamentos, carimbo, tabela de ferros, notas e o modelo do código.

> Exemplo: o peso da tabela de aço vem com 7,5 % a mais, para perdas. Se a sua construtora já soma as perdas dela, mude **Acréscimo no peso** para 0. Uma folha com 400 kg de aço mostra 400 × 1,075 = **430 kg** com o acréscimo.
