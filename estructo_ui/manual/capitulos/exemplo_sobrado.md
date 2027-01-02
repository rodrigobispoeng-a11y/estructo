Este capítulo monta um sobrado do zero até o relatório do processamento. Siga com o programa aberto ao lado. No fim, você terá usado os comandos principais.

## O que vamos montar

Um sobrado de 10 × 5 m, com dois vãos de 5 m, térreo sobre o solo, um pavimento superior e a cobertura em laje.

![O pavimento Superior pronto, na planta e no 3D](exemplo_superior.png)

| Dado | Valor |
|---|---|
| Pilares | P1 a P6, 20 × 40 cm, a maior dimensão em y |
| Vigas | V1 a V5, 15 × 40 cm |
| Lajes | L1 e L2, maciças, h = 12 cm |
| Concreto | fck 30 MPa (padrão do projeto novo) |
| Revestimento no Superior | 0,10 tf/m² |
| Sobrecarga no Superior | 0,15 tf/m² |
| Paredes sobre as vigas do Superior e do Térreo | 0,50 tf/m |
| Cobertura | 0,10 tf/m² permanente e 0,10 tf/m² de sobrecarga |
| Solo | σadm = 20 tf/m², sapatas apoiadas a 1,50 m de profundidade |

> Atenção: são valores de exemplo, escolhidos para dar números redondos. No seu projeto, tire as cargas da NBR 6120 e a tensão admissível do relatório de sondagem.

## Passo 1: projeto e pavimentos

1. {cmd:projeto.novo} (`Ctrl+N`). Obra «Sobrado exemplo», edifício «Sobrado». Avance até o fim e clique em **Criar projeto**.
2. Abra {onde:projeto.edificio}. Na aba **Gerais**, escolha uso Residencial e fundação Sapatas.
3. Na aba **Pavimentos**, use **Adicionar acima** até ter as quatro linhas da figura e preencha o nome, o tipo e o pé-direito. A cota se calcula de baixo para cima.
4. Clique em **OK**.

![Os quatro pavimentos do sobrado, com o corte esquemático à esquerda](projeto_pavimentos.png)

> Atenção: o pé-direito de um pavimento é a distância até o pavimento **de baixo**. O Térreo está na cota 0,00 e a Fundação na cota −1,00, por isso o pé-direito do Térreo é 1,00 m.

## Passo 2: pilares

1. Na árvore, dê dois cliques no pavimento **Superior**. O modelador abre.
2. Com o cursor na planta, tecle `P`. Na janela de inserção, ponha b = 20 cm, h = 40 cm e inserção no **Centro**, e confirme.
3. Digite `0;0` e Enter. O P1 aparece na origem.
4. Os outros pilares ficam em x = 5 e 10 m e em y = 0 e 5 m. Digite cada posição em centímetros, com `#` na frente: `#500;0`, `#1000;0`, `#0;500`, `#500;500` e `#1000;500`, com Enter depois de cada uma.
5. `Esc` encerra o comando. {cmd:ver.lado_a_lado} e o botão **Enquadrar** ajudam a ver tudo.

![Os seis pilares lançados, com as opções do comando na linha de contexto](pilar_lancando.png)

O `#` quer dizer coordenada da planta, contada da origem. Sem ele, `500;0` conta a partir do último ponto, quando há um. Também dá para clicar direto na planta.

Os pilares já nascem na Fundação e vão até a Cobertura, e por isso aparecem em todas as plantas. O {cap:pilares} mostra como mudar isso.

## Passo 3: vigas

1. Tecle `V`. Seção 15 × 40 cm, referência pelo **Eixo** e **Captura no pilar** desligada.
2. Clique no centro do P1 e depois no centro do P3. Enter lança a V1, que passa pelo P2.
3. Do mesmo modo, lance a V2 do P4 ao P6, a V3 do P1 ao P4, a V4 do P2 ao P5 e a V5 do P3 ao P6.

> Atenção: com a captura no pilar em **Vértice**, que é o padrão, a viga trava no canto mais próximo do pilar e não no centro. É o que se quer numa viga de fachada, mas neste exemplo ela sairia do eixo.

![As cinco vigas do pavimento](viga_lancadas.png){w=75}

## Passo 4: lajes

1. Clique em {cmd:modelagem.laje}, com h = 12 cm.
2. Clique dentro do vão da esquerda. O programa acha o contorno fechado pelas vigas e o destaca.
3. Confirme com Enter e clique onde vai o título. A L1 está pronta.
4. Repita no vão da direita para a L2.

![O vazio entre as vigas, destacado antes da confirmação](laje_vazio.png){w=75}

## Passo 5: cargas do Superior

1. Clique no título da L1, o nome dela na planta. Clicar no meio da laje não a seleciona. A janela de cargas trabalha com um elemento por vez.
2. Abra {onde:lajes.carregamentos}. Com **Adicionar**, lance 0,10 tf/m² permanente («Revestimento») e 0,15 tf/m² variável. Clique em **OK** e repita na L2.
3. Selecione cada viga, uma por vez, e abra o mesmo comando. Lance 0,50 tf/m permanente («Parede»).

![Cargas por área da laje L1](laje_cargas.png){w=70}

O peso próprio sai da geometria e não entra nessa janela.

## Passo 6: copiar para as outras plantas

1. Ainda no Superior, abra {onde:modelagem.copiar_planta}. Deixe só **Vigas** marcado, escolha **Térreo** e clique em **Copiar**.
2. Abra o comando de novo, com **Vigas** e **Lajes** marcados, e escolha **Cobertura**.
3. Vá à Cobertura pela lista de pavimentos da linha de contexto. Em cada laje, troque as cargas por 0,10 permanente e 0,10 variável. Em cada viga, apague a carga de parede.

![Copiar planta: o que copiar e para onde](planta_copiar.png){w=45}

## Passo 7: sapatas

1. Vá à planta **Fundação** e abra {onde:fundacoes.sapata}.
2. Preencha como na figura: isolada, abas iguais de 0,55 m, h1 = 0,60 m e h0 = 0,35 m. Clique em **Aplicar**.
3. Selecione o P1 e tecle Enter. A sapata aparece embaixo dele e o comando termina.
4. Selecione o pilar seguinte e tecle Enter: a janela volta preenchida. Clique em **Aplicar** e tecle Enter de novo. Faça assim até o P6.
5. Selecione as seis sapatas, com `Ctrl` e um clique em cada uma. A caixa de seleção pegaria também os pilares. Em **Propriedades**, no grupo **Solo**, informe σadm = 20 tf/m² e Df = 1,50 m. Clique em **Aplicar**.

![Dados da sapata isolada](exemplo_sapata.png){w=55}

![As seis sapatas na planta da Fundação](exemplo_fundacao.png)

## Passo 8: processar

1. Clique em **Processar** no alto da tela (`F5`).
2. Deixe **Processamento global** e os grupos marcados, e clique no botão **Processar**. O andamento aparece numa janela e o programa continua livre.

![O que será processado](exemplo_processar.png){w=70}

## Passo 9: ler o relatório

No fim, o programa abre os relatórios. A primeira tabela conta quantos elementos atendem em cada grupo. Neste exemplo atendem 14 das 15 vigas, os 6 pilares, as 4 lajes e as 6 sapatas.

![Relatório do processamento do sobrado](exemplo_relatorio.png)

- **O que conferir primeiro** lista o que não atende e, depois, o que atende com aviso. A V4 do Superior não atende: a fissura no meio do vão daria 0,301 mm, e o limite é 0,3 mm. O {cap:dimensionamento} mostra como resolver.
- Cinco vigas têm aviso porque a ligação da mesa com a alma pede mais armadura transversal do que a mínima. Não é erro: a armadura da laje que cruza a viga conta para isso, se estiver ancorada.
- As sapatas têm aviso porque o projeto não tem sondagem, e sem ela o programa não calcula recalques.
- **Mais solicitados** mostra onde há menos folga. Aqui é a tensão no solo sob a S5, a sapata do pilar central.
- Clique no nome de um grupo ou de um elemento para ver a verificação inteira.

> Exemplo: se você usar abas de 0,50 m e h1 = 0,50 m, as sapatas dos pilares centrais passam da tensão admissível, e nas dos cantos o arranque do pilar não cabe na altura. O relatório diz isso, com a conta. Aí é mudar as medidas com {cmd:fundacoes.alterar}, uma sapata por vez, e processar de novo.

## Confira à mão o total de cargas

Antes de olhar armadura, confira se a carga que chega à fundação é a que você espera. A conta é rápida e pega os erros mais graves: laje sem carga, parede esquecida, pavimento a mais. O concreto pesa 25 kN/m³, ou 2,55 tf/m³.

| Parcela | Conta | Total (tf) |
|---|---|---|
| Lajes do Superior | 50 m² × (0,12 × 2,55 + 0,10 + 0,15) | 27,8 |
| Lajes da Cobertura | 50 m² × (0,12 × 2,55 + 0,10 + 0,10) | 25,3 |
| Paredes | 2 pavimentos × 35 m × 0,50 | 35,0 |
| Vigas | 3 pavimentos × 35 m × 0,15 × 0,40 × 2,55 | 16,1 |
| Pilares | 6 × 7,00 m × 0,20 × 0,40 × 2,55 | 8,6 |
| Concreto contado duas vezes (laje dentro da viga) | 2 × 35 m × 0,15 × 0,12 × 2,55 | −3,2 |
| **Soma** | | **109,5** |

O total foi somado antes de arredondar as parcelas. O programa dá 108,9 tf na soma dos seis pilares, 0,6 % a menos. A diferença é o pedaço de viga que fica dentro dos pilares, que a conta à mão soma duas vezes.

## Daqui em diante

Com o edifício processado, siga para as armaduras ({cap:armaduras}) e para as folhas ({cap:documentacao}). Guarde este projeto: ele serve para experimentar os comandos dos próximos capítulos sem risco.
