Um pilar é um elemento do edifício inteiro: você o lança uma vez, e ele aparece em todas as plantas entre o pavimento em que nasce e o pavimento em que morre.

## Lançar

1. {onde:modelagem.pilar}.
2. Confira os dados na janela de inserção. Eles continuam à mão na linha de contexto enquanto o comando está ativo.
3. Clique na posição de cada pilar. `Esc` termina.

![Opções do comando Pilar na linha de contexto](pilar_barra.png)

| Opção | O que é |
|---|---|
| Seção | Uma seção já usada no projeto, ou as medidas ao lado |
| b e h | Largura em x e altura em y, antes de girar |
| Ângulo | Giro em torno do ponto de inserção |
| Inserção | Que ponto da seção cai no clique: centro ou um dos quatro cantos. `F2` troca |
| Forma | Retangular, em L, em U, em T ou circular |
| Trabalha em | Compressão, que é o comum, ou tração, tirante e escora |

`F4` gira o pilar 90° durante o lançamento.

> Dica: para alinhar o pilar com a face da parede, use a inserção pelo canto e clique no canto da parede na arquitetura de fundo.

Com os eixos de locação prontos, {cmd:pilares.inserir_em_eixos} põe um pilar em cada cruzamento escolhido. O {cmd:pilares.inclinado} pede o pé num pavimento e o topo no outro.

## Onde nasce e onde morre

Selecione o pilar e abra {cmd:pilares.nascer_morrer}. Clique no corte: o primeiro clique escolhe onde ele nasce, o segundo onde morre.

![O trecho do pilar P2, da Fundação à Cobertura](pilar_nasce_morre.png){w=50}

Um pilar que nasce sobre uma viga é um pilar de transição. Nesse caso, escolha o pavimento da viga em **Nasce na planta** e, nas propriedades, diga em **Nasce em** que ele se apoia na viga.

## Mudar a seção ao longo da altura

Há dois caminhos:

- {onde:pilares.secoes_por_planta} mostra uma tabela com b e h em cada pavimento.
- Nas propriedades, **Alterar a seção em** diz onde vale a mudança: em todas as plantas ou só em parte delas.

![Seção do pilar em cada planta](pilar_secoes_planta.png){w=42}

> Exemplo: num prédio de dez andares, o P5 pode ter 20 × 80 cm até o 4º andar e 20 × 60 cm daí para cima. O ponto de inserção define que face fica alinhada: com a inserção no canto, a face da fachada não sai do lugar.

Na planta em que a seção muda, o desenho mostra as duas: a parte que continua fica hachurada e a que morre fica sem hachura.

## Propriedades do pilar

![Pilar P2 selecionado e as propriedades dele](pilar_propriedades.png)

- **Modelo**: recebe vento, pilar-parede, não linearidade e pilar inclinado.
- **Grelha**: como o pilar apoia a laje e as vigas na grelha do pavimento, e se a armadura de punção é obrigatória.
- **Pórtico**: base articulada ou com molas.
- **Detalhamento**: cobrimento e fck próprios, pé-direito duplo e coeficientes de flambagem.

O que fica sem preencher segue os critérios do projeto. Mude só o que for exceção.

## Numeração

Os pilares se numeram na ordem de lançamento. No fim, {cmd:pilares.renumerar} ordena todos pelo critério de numeração. Faça isso antes de emitir, porque o número aparece em todas as folhas.

## Conferir

{cmd:pilares.interferencias} acha pilar sobre pilar e pilar dentro de abertura. Os envolvidos ficam selecionados na planta.
