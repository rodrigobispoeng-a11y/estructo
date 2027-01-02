O programa resolve dois modelos. A **grelha** de cada pavimento dá os esforços das lajes e das vigas. O **pórtico espacial** junta pilares e vigas do edifício inteiro e dá os esforços dos pilares, das fundações e o efeito do vento.

## Processar

{onde:analise.processar} (`F5`) faz tudo: monta os modelos, resolve, dimensiona e detalha. O passo a passo está no {cap:exemplo_sobrado}.

- Se o modelo tem erro de consistência, o programa mostra a lista e não processa.
- Depois de mudar o modelo, processe de novo. Até lá, os resultados na tela são do modelo antigo.
- **Só o pavimento** é para ajustar um andar. Antes de emitir, processe o edifício inteiro.

As janelas deste capítulo também abrem sem processar: cada uma resolve o modelo de que precisa.

## Ver o modelo que foi calculado

{onde:analise.modelo_analitico} abre o modelo de barras, sem o concreto. Escolha em **Modelo** o pórtico ou a grelha de um pavimento.

![Grelha do Superior com as cargas do peso próprio](ana_modelo.png)

Use esta janela quando um resultado parecer estranho. Veja se:

- a viga chega mesmo ao pilar, sem barra solta;
- os vínculos estão onde você espera;
- a carga aparece em todas as barras da laje. Troque o caso em **Cargas do caso**.

## Esforços no edifício

{onde:analise.visualizador_esforcos} mostra os diagramas em 3D, com as cores na legenda.

![Momentos fletores do pórtico, envoltória do estado limite último](ana_esforcos.png)

- No alto, escolha o modelo, o caso ou a combinação e o intervalo de pisos.
- **N**, **T**, **Vy**, **Vz**, **My** e **Mz** trocam o esforço. **Desloc.** mostra a deformada.
- Clique numa barra, ou no nome dela na árvore, para ler os valores ao longo do comprimento.
- **Somatório** dá a soma das reações. Escolha antes um caso de carga, porque na envoltória não há soma. Some os casos e compare com o total do {cap:cargas}.

No sobrado, os momentos maiores ficam nas vigas que chegam ao P2 e ao P5, os pilares centrais. É o esperado: eles recebem vigas dos dois lados e cerca do dobro da carga.

## Esforços num pavimento

{cmd:analise.diagramas}, {cmd:analise.deformada} e {cmd:analise.reacoes} abrem a mesma janela, cada um já no seu resultado, com a grelha do pavimento atual.

![Deformada da grelha do Superior](ana_deformada.png)

Comece pela **deformada**. Ela mostra num olhar se o pavimento trabalha como você pensou: as lajes descem no meio, as vigas bem menos e os apoios ficam parados. Uma laje que desce até a borda perdeu um apoio.

> Atenção: a deformada desta janela é a da análise elástica, na combinação escolhida. A flecha que se compara com o limite da norma leva em conta a fissuração e o tempo, e está no relatório da viga e da laje.

## Diagramas de uma viga

Selecione a viga na planta e abra {onde:analise.diagramas_viga}.

![Diagramas da V1 do Superior](ana_diagramas_viga.png)

- Marque uma ou mais combinações à direita, ou **Envoltória**.
- **Valores** traz a tabela ponto a ponto, e **Resumo**, os máximos.
- **Exportar imagem** e **Exportar DXF** levam o desenho para o memorial.
- Os rótulos dizem Mk e Vk, mas nas combinações ELU os valores já têm os coeficientes: são os de cálculo.

> Exemplo: confira a V1 à mão. Ela recebe o peso próprio (0,15 × 0,40 × 2,55 = 0,153), a parede (0,50) e um quarto de cada laje: 6,25 m² × 0,556 / 5,00 m = 0,695. São 1,348 tf/m, ou 1,887 tf/m com o coeficiente 1,4.
>
> Num vão de 5,00 m, q·L²/8 = 1,887 × 25 / 8 = **5,90 tf·m**. Com a carga da laje tomada como uniforme (NBR 6118, 14.7.6.1), é isso que devem somar o momento no meio do vão e a média dos momentos nos apoios, seja qual for a rigidez deles. No programa, 2,53 + (1,43 + 4,90) / 2 = **5,7 tf·m**. A diferença é de 3 %: a ordem de grandeza confere. Uma diferença de 20 % pediria explicação.

## Estabilidade global

Com o vento lançado ({cap:cargas}), {onde:analise.estabilidade} diz se o edifício é de nós fixos ou móveis.

![Estabilidade do sobrado com vento de 35 m/s](ana_estabilidade.png)

- **γz** até 1,10: nós fixos, e os efeitos de segunda ordem globais podem ser desprezados.
- **γz** entre 1,10 e 1,30: nós móveis. O programa aumenta os esforços horizontais por 0,95 × γz.
- **γz** acima de 1,30: a estrutura é flexível demais. Aumente pilares na direção fraca, ligue pilares com vigas ou crie um núcleo.
- **Deslocamentos de serviço** compara o balanço no topo com H/1700 e entre pisos com hi/850.
- Clique numa combinação para ver a conta inteira em **Explicação**.

> Exemplo: o vento a 90° dá 1,05 tf no Térreo, 2,11 no Superior e 1,05 na Cobertura, que ficam a 1, 4 e 7 m da fundação. O momento de tombamento é 1,05 × 1 + 2,11 × 4 + 1,05 × 7 = 16,8 tf·m. O programa mostra **M1 = 16,9**, com mais casas.
>
> As cargas verticais, com o edifício já deslocado, somam M2 = 0,20 tf·m. Então γz = 1 / (1 − (1,4 / 1,1) × 0,20 / 16,9) = **1,015**. O sobrado é de nós fixos, com folga.

> Nota: o γz vale para edifícios de quatro andares ou mais. Em edifício mais baixo, como este, olhe também o α, que a tabela mostra ao lado.

## Recursos para casos especiais

| Situação | Comando |
|---|---|
| Solo deformável, recalque diferente entre pilares | {cmd:analise.interacao_solo}. Pede sondagem em cada fundação |
| γz alto, ou pilares muito esbeltos | {cmd:analise.nlfg}. Usa a armadura detalhada de cada barra |
| Estrutura de aço com folga demais | {cmd:metalica.otimizar_perfis} |

## Os avisos de validação

As janelas de análise trazem um aviso de que os resultados estão em validação. Leve a sério: confira por uma conta à parte o que for decidir o projeto. As contas deste capítulo são um bom começo, e cada uma cabe em poucas linhas.
