Os dados gerais vêm antes do desenho: pavimentos, materiais, cobrimentos e critérios valem para tudo o que for lançado depois.

## Obra e edifícios

Um projeto é uma obra com um ou mais edifícios. Cada edifício tem os seus pavimentos, o seu pórtico e as suas folhas. Use edifícios separados quando houver junta de dilatação: cada corpo é um edifício.

{onde:projeto.edificio} abre os dados, em abas. O corte esquemático da esquerda acompanha o que você muda.

![Dados do edifício, aba Gerais](projeto_gerais.png)

| Aba | O que tem |
|---|---|
| Gerais | Nome, uso, tipo de estrutura, norma, fundação e os dados da obra |
| Modelo | Como as lajes entram na análise |
| Pavimentos | Cotas, pé-direito, repetições e fck por pavimento |
| Materiais | Concreto e aço de cada tipo de elemento |
| Cobrimentos | Classe de agressividade e cobrimentos |
| Vento | V0, fatores e direções |
| Empuxo | Empuxo de terra sobre o edifício |
| Temperatura | Variação de temperatura e retração |
| Critérios | Atalhos para os critérios do edifício |

## Pavimentos

![Tabela de pavimentos](projeto_pavimentos.png)

- **Pé-direito** é a distância do pavimento até o **de baixo**. Mudar um pé-direito muda as cotas dos que estão acima.
- **Repetições** serve para o pavimento tipo: uma planta só, com o número de vezes que ela se repete.
- **Tipo** diz o que o pavimento é (Fundação, Térreo, Tipo, Cobertura e outros). O tipo aparece nos nomes das folhas e em algumas regras de cálculo.
- **fck** pode ser diferente num pavimento. «Do edifício» segue a aba Materiais.
- **Níveis auxiliares** são alturas intermediárias da mesma planta, como um patamar de escada ou uma laje rebaixada.

> Exemplo: um prédio com térreo, seis tipos e cobertura tem quatro linhas na tabela: Fundação, Térreo, Tipo com 6 repetições e Cobertura. Você lança quatro plantas, não nove.

## Modelo de análise

![Escolha do modelo de análise](projeto_modelo.png)

- **Modelo IV** é o padrão. O pórtico espacial tem vigas e pilares; as lajes são calculadas em grelhas, e as reações delas chegam às vigas como carga.
- **Modelo VI** põe também as lajes no pórtico. É mais pesado e serve quando a laje participa da estabilidade, como em lajes lisas.

A escolha vale no próximo processamento, e você pode trocar quantas vezes quiser.

## Materiais, durabilidade e incêndio

{onde:projeto.materiais} guarda os concretos e aços do projeto, com as propriedades que o cálculo usa. Num projeto novo a lista vem vazia: **Incluir biblioteca padrão** traz C25 a C40, CA-50 e CA-60, e você completa com o que faltar. Com o módulo de elasticidade em branco, vale o da norma. O concreto de cada tipo de elemento se escolhe nos dados do edifício.

![Cobrimentos pela classe de agressividade](projeto_cobrimentos.png)

- Em **Cobrimentos**, escolha a classe de agressividade e o programa traz os mínimos da NBR 6118 (Tabela 7.2). Você pode adotar outro valor. Se ele for diferente do mínimo, a justificativa é obrigatória e sai no memorial.
- {cmd:projeto.incendio} guarda o tempo requerido de resistência ao fogo. Com ele, o processamento confere vigas, lajes e pilares pela NBR 15200.

## Critérios

Tudo o que o programa decide por regra está na {cmd:projeto.criterios}: coeficientes, limites, modelos de cálculo, bitolas, espaçamentos e padrões de desenho. Cada critério mostra o valor padrão ao lado do seu.

![Central de critérios](projeto_criterios.png)

- Busque pelo nome ou pelo símbolo, como «flecha» ou «ψ2».
- {cmd:projeto.criterios_alterados} mostra só o que você mudou. Vale abrir essa lista antes de emitir o projeto.
- Ao mudar um critério, a janela diz quais resultados deixam de valer e precisam ser processados de novo.
- Um critério pode valer para o escritório, para o projeto, para o edifício ou para um pavimento. O mais próximo do elemento tem a vez.

> Dica: quando o projeto estiver com os critérios do jeito do escritório, use {cmd:projeto.biblioteca_salvar}. No projeto seguinte, {cmd:projeto.biblioteca_aplicar} traz os materiais e critérios de uma vez e mostra o que vai mudar antes de aplicar.

## Unidades

{cmd:projeto.unidades} muda a unidade e as casas decimais de cada grandeza na tela. O cálculo não muda: por dentro, o programa trabalha sempre em kN e m.
