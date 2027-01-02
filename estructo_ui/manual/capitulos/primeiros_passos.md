O Estructo modela, analisa, dimensiona e detalha edifícios. Você lança a estrutura na planta de cada pavimento, o programa monta o pórtico espacial e as grelhas, dimensiona vigas, pilares, lajes e fundações pela NBR 6118 e gera as armaduras, as folhas e o memorial.

![O sobrado do exemplo guiado, com as sapatas, visto no 3D do modelador](exemplo_3d.png){w=70}

## O caminho de um projeto

A barra de etapas, no alto da tela, segue a ordem do trabalho. Não é obrigatório ir em sequência, e qualquer etapa pode ser revista depois.

| Etapa | O que você faz nela | Capítulo |
|---|---|---|
| Projeto | Obra, pavimentos, materiais, cobrimentos e critérios | {cap:projeto} |
| Modelo | Pilares, vigas, lajes, escadas e fundações na planta | {cap:planta} |
| Cargas | Cargas verticais, vento, desaprumo e combinações | {cap:cargas} |
| Análise | Processar e ver esforços e deslocamentos | {cap:analise} |
| Dimensionamento | Conferir vigas, pilares, lajes e fundações | {cap:dimensionamento} |
| Armaduras | Gerar e ajustar o detalhamento | {cap:armaduras} |
| Documentação | Montar e emitir folhas, tabelas e memorial | {cap:documentacao} |
| BIM | Trocar o modelo com outros programas | {cap:bim} |

As etapas Geotecnia, Protensão e Ferramentas ficam no fim da barra e servem a quem precisa delas.

## Criar o primeiro projeto

1. Abra o menu **Arquivo**, no canto esquerdo do alto, e escolha {cmd:projeto.novo} (`Ctrl+N`).
2. Na página **Identificação**, escreva a obra, o cliente, os autores e o nome do primeiro edifício. Só a obra e o edifício fazem falta agora; o resto pode ser completado depois.
3. Avance pelas páginas do local e de unidades e norma. O padrão é tf, m e cm na tela e a NBR 6118:2023 com a emenda de 2026.
4. No **Resumo**, confira as pendências e clique em **Criar projeto**.

![Primeira página do assistente de projeto novo](projeto_novo.png){w=60}

O projeto nasce com um pavimento só, a Fundação. Os outros entram nos dados do edifício, que é o próximo passo. O {cap:exemplo_sobrado} faz isso com números.

> Dica: se você tem um edifício parecido, comece por um template. {cmd:projeto.novo_edificio} pergunta o modelo de partida, e o botão «Salvar como template…» dos dados do edifício guarda o seu.

## Salvar e recuperar

{cmd:projeto.salvar} (`Ctrl+S`) grava tudo num arquivo só, com extensão `.estr`: modelo, critérios, resultados guardados e folhas. Na primeira vez, o programa pergunta o nome e a pasta.

- O programa salva sozinho de tempos em tempos e guarda versões numa pasta ao lado do arquivo, com o nome da obra seguido de `_versoes`. Para voltar a uma delas, use {cmd:ferramentas.versoes}.
- Se o computador desligar no meio do trabalho, o programa oferece a cópia de recuperação na próxima abertura.
- O intervalo do salvamento, quantas versões ficam e as pastas se mudam em {cmd:programa.configuracoes}.

## Desfazer

`Ctrl+Z` desfaz e `Ctrl+Y` refaz. Vale para todas as alterações do modelo, inclusive as que mudam muitos elementos de uma vez, como copiar uma planta: um `Ctrl+Z` desfaz a cópia inteira.

> Atenção: cada pavimento tem a sua sequência de desfazer. Para desfazer uma alteração, volte ao pavimento em que você a fez. A cópia de uma planta se desfaz no pavimento de origem.

## Como ler este manual

- O nome de um comando em verde é um link. Clicar nele abre a ajuda do comando, de onde você também pode executá-lo.
- O caminho de um comando aparece na ordem etapa, aba e grupo. Exemplo: {onde:modelagem.pilar}.
- As figuras abrem no tamanho original com um clique.
- No fim de cada capítulo há uma tabela com todos os comandos do assunto. Ela vem do próprio programa e está sempre igual ao que aparece na sua tela. Quando um comando ainda não funciona, a tabela diz «em construção».
- Este manual inteiro pode ser gravado em PDF pelo botão **Exportar em PDF…**, no alto da janela.
