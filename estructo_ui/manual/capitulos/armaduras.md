O Processar (`F5`) já desenha a armadura de vigas, pilares, lajes e fundações. Este capítulo é sobre conferir cada desenho, mudar o que você faria de outro jeito e deixá-lo pronto para a folha.

## Abrir um detalhe

1. Na planta, selecione o elemento.
2. {onde:detalhamento.armaduras}. O detalhe abre no editor, que ocupa a tela toda.
3. Para passar ao próximo sem fechar, use as setas ao lado de **Detalhe**, no alto.

![Detalhe da V4 do Superior](arm_viga.png)

Na lateral direita estão as três coisas que se olham primeiro:

- **Propriedades** do que estiver selecionado no desenho. Clique num ferro para ver e mudar os dados dele.
- **Adotada × calculada** compara o aço desenhado com o que o cálculo pede. A última coluna é a divisão dos dois e deve ficar em 1,00 ou mais.
- **Conferência** lista o que está incoerente no desenho. Com «sem avisos», pode seguir.

Se no lugar da armadura aparecer a tarja «Impossível dimensionar», nenhum arranjo atende. O motivo está no relatório do elemento. Mude a seção ou a carga e processe de novo.

> Exemplo: na V4, o ferro de baixo é o N3, duas barras de 16 mm. A parte reta tem 534 cm e cada dobra, 19 cm. O comprimento é 534 + 19 + 19 = **572 cm**, o C=572 do desenho. A área é 2 × π × 1,6² / 4 = **4,02 cm²**, contra 3,18 do cálculo: 4,02 / 3,18 = 1,26.

{cmd:armaduras.detalhar} refaz os detalhes de pilares, fundações e escadas sem processar o edifício inteiro. O que você editou ou marcou como verificado não é refeito: o detalhe ganha o sinal ⚠ quando o cálculo novo daria outro desenho.

## Mudar a armadura de uma viga

Há dois caminhos, e eles são diferentes:

| Caminho | O que acontece |
|---|---|
| Aba **Viga** | Você muda a regra, e o programa refaz o detalhe pelo cálculo |
| Aba **Armaduras** | Você muda o desenho, ferro por ferro. A conta da direita acompanha |

Prefira a aba **Viga** sempre que ela tiver o que você precisa. A mudança fica guardada na viga e vale também no próximo Processar.

O caso mais comum é trocar a bitola. Clique em **Impor bitola**, na aba **Viga**. Cada linha é uma seção: o vão, com a armadura de baixo, e cada apoio, com a de cima. Em «Cálculo», o programa escolhe.

![Impor bitola na V4](arm_impor.png){w=55}

> Exemplo: o {cap:dimensionamento} terminou com a V4 do Superior fissurando 0,301 mm no vão, para um limite de 0,3. Escolha **10 mm** em Vão 1 (positivo) e clique em **Processar**. O vão passa a ter cinco barras em duas camadas, com 5 × 0,785 = **3,93 cm²**. A fissura cai para **0,224 mm** e as 15 vigas atendem, sem mexer na altura.

![A V4 com cinco barras de 10 mm no vão](arm_viga_depois.png)

> Atenção: barra fina só ajuda se a área não cair muito. Com **12,5 mm** seriam três barras, 3 × 1,227 = **3,68 cm²**. Bastam para a flexão, que pede 3,18, mas a tensão no aço sobe e a fissura piora: **0,316 mm**. Depois de trocar a bitola, veja sempre a fissura no relatório.

O resto da aba **Viga**:

- **Diagramas** mostra momento e cortante sobre o desenho.
- **Faixa de estribos**, **Editar faixa** e **Mover fronteira** mudam o espaçamento por trecho.
- **Inserir furo**, **Editar furo** e **Verificar furo** tratam das passagens de tubo. O {cap:bim} traz um exemplo.
- **Adicionar corte** desenha mais uma seção, e **Armadura lateral** põe a armadura de pele no trecho que você marcar.

## Mexer nos ferros

Na aba **Armaduras**, os comandos valem para qualquer elemento:

| Para | Use |
|---|---|
| Desenhar uma barra nova | **Ferro reto** ou **Ferro genérico** |
| Transformar uma linha do desenho em barra | **Linha em ferro** |
| Repetir a barra num trecho | **Faixa** |
| Esticar ou encurtar | **Posições › Mover ponta** |
| Emendar | **Posições › Quebrar ferro**, que já faz o traspasse |
| Somar dois ferros iguais | **Posições › Juntar ferros** |
| Arrumar a numeração | **Posições › Renumerar** |
| Pôr a tabela no desenho | **Tabela de ferros** e **Resumo de aço** |

O botão direito sobre um ferro traz os mais usados. **Desfazer** funciona dentro do editor, passo a passo.

A aba **Desenhar** tem linhas, textos, cotas e hachuras para completar o detalhe. **Modificar** move, copia e apara. **Exibir** liga e desliga as camadas.

## Pilares

O detalhe do pilar traz todos os lances: a seção à esquerda e a elevação à direita.

![Detalhe do P2](arm_pilar.png)

Para trocar as barras de um lance, use **Pilar › Escolher alojamento**. A lista só tem arranjos que atendem, na ordem de preferência do programa, com a área e o aproveitamento de cada um.

![Arranjos possíveis para o P2](arm_alojamento.png){w=65}

> Exemplo: o P2 usa 4 barras de 12,5 mm, com 4,91 cm². Seis de 10 mm somam 6 × 0,785 = **4,71 cm²** e também atendem, com 21 % de aproveitamento em vez de 20 %. Só que são duas barras a mais para emendar em cada lance, e por isso o programa fica com as quatro.

- **Copiar lance** leva a armadura de um lance para outro.
- **Adicionar grampo** e **Estribo pelas barras** travam as barras longe dos cantos.
- **Verificar seção** confere a seção como está desenhada, com as suas mudanças.

## Lajes

Selecione qualquer laje. O detalhe é do pavimento inteiro, e **Planta**, no alto, troca entre armaduras positivas e negativas.

![Armadura positiva do Superior](arm_laje.png)

- **Visualizar** mostra sobre o desenho as faixas e os diagramas que deram origem à armadura.
- **Faixas** junta, corta e explode as faixas. Duas faixas quase iguais viram uma, e a obra agradece.
- **Barras** divide, une e cota as pontas.
- **Punção no pilar** serve às lajes apoiadas direto em pilares.

> Exemplo: no Superior, a Conferência diz que N1 e N3 são o mesmo ferro com marcas diferentes. São 41 barras de 6,3 mm em cada laje, com o mesmo comprimento de 516 cm. Clique em **Posições › Renumerar**: o N3 vira N1, e a obra corta 82 barras iguais numa posição só.

> Nota: a memória de cálculo de cada laje está no botão **Grelha e esforços**, embaixo, em **Memória da laje**.

## Fundações

![Detalhe da S2](arm_sapata.png)

Sapatas e blocos abrem do mesmo jeito, com planta, cortes e a malha comparada com o cálculo.

> Exemplo: na S2 há 15 barras de 10 mm numa direção, 15 × 0,785 = **11,78 cm²**, para 11,62 do cálculo. Sobra 1 %. Não tire barra daqui.

{cmd:armaduras.sapata} e {cmd:armaduras.alavanca} são aplicações avulsas: você digita as medidas e o desenho sai, mesmo sem edifício. {cmd:armaduras.muro} e {cmd:armaduras.escada} abrem o detalhe do muro ou da escada selecionados na planta.

## Ver em 3D

**Ferros em 3D**, embaixo, mostra as barras dentro do concreto. Clique numa barra para ver os dados dela. A seleção acompanha o desenho: o ferro escolhido aqui fica escolhido lá.

![Armadura da V4 em 3D](arm_3d.png){w=80}

## Terminar

- **OK** grava e fecha.
- **Salvar e verificar** grava e marca o detalhe com um cadeado. É o seu «conferi este». Dá para editar depois: o programa avisa quando você for salvar.
- **Igualar elementos similares** junta num detalhe só até cinco elementos com a mesma geometria e a mesma armadura. Nada é igualado sem você pedir.

Com os detalhes conferidos, monte as folhas: {cap:documentacao}.
