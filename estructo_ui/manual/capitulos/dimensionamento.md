O Processar (`F5`) já dimensiona tudo. Este capítulo é sobre ler o resultado e decidir o que fazer com ele.

## Por onde começar

1. Abra {onde:analise.relatorios}. A primeira tabela diz quantos elementos atendem em cada grupo.
2. Resolva o que está em **O que conferir primeiro**, de cima para baixo.
3. Clique no nome do elemento para ver as verificações dele.
4. Veja **Mais solicitados**: são os elementos sem folga para uma mudança de última hora.

Quando terminar de conferir um grupo, abra a página dele e clique em **Marcar o grupo como conferido**. Se o resultado mudar depois, a coluna **Conferência** avisa.

> Nota: «OK com avisos» não é erro, mas pede uma decisão sua. Leia o aviso antes de aceitar.

## Vigas

{onde:dimensionamento.vigas.resultados} traz as vigas do pavimento atual, uma linha por seção: cada apoio e cada vão.

![Vigas do Superior](dim_vigas.png)

- **As calc.** é a armadura que o momento pede. **As adot.** é a maior entre ela e a mínima.
- **Estribos** e **Flecha / limite** aparecem na linha do vão.
- **Situação** diz **Verificar** quando flexão, cortante, flecha ou fissura passa do limite. Vibração, furos e ancoragem ficam no relatório.

> Exemplo: confira a armadura da V1 sobre o P2. Md = 4,90 tf·m, seção de 15 × 40 cm, d = 34,8 cm, concreto C30 e aço CA-50.
>
> Por centímetro de altura comprimida, o concreto resiste a 0,85 × (0,300 / 1,4) × 15 = 2,73 tf. A altura comprimida é y = 34,8 − √(34,8² − 2 × 490 / 2,73) = 5,6 cm, e o braço, z = 34,8 − 5,6 / 2 = 32,0 cm. O aço é 490 / (4,35 × 32,0) = **3,52 cm²**, o mesmo da tabela.

## Quando a viga não atende

No sobrado, a V4 do Superior aparece no topo da lista. Clique nela.

![Relatório da V4 do Superior](dim_v4.png)

Flexão, cortante e flecha estão bem. O problema é a **fissura**: 0,301 mm no meio do vão, contra 0,3 mm. São duas barras de 16 mm trabalhando com tensão alta.

O que se pode fazer, do mais simples ao mais caro:

| Medida | Como |
|---|---|
| Barras mais finas, na mesma área | **Impor bitola**, no editor da viga ({cap:armaduras}) |
| Seção mais alta | Painel Propriedades, com a viga selecionada |
| Menos carga, ou mais um apoio | Mudança no lançamento; converse com a arquitetura |

> Exemplo: selecione a V4 do Superior, mude **Altura** de 40 para **50 cm** no painel Propriedades, clique em **Aplicar** e processe de novo. As 15 vigas atendem, mas por pouco: a fissura fica em **0,298 mm**. O momento no vão subiu de 4,83 para 6,29 tf·m, porque a viga mais rígida puxa carga, e a tensão no aço quase não mudou.
>
> Com 45 cm nem isso: a fissura dá 0,304 mm. É por isso que, contra fissura, barras mais finas valem mais do que altura.

## Pilares

{onde:dimensionamento.pilares.resultados} traz uma linha por lance. O nome do lance é o do piso em que ele termina.

![Pilares do sobrado](dim_pilares.png)

- **Nd máx**, **Mxd máx** e **Myd máx** são os maiores valores do lance, e podem ser de combinações diferentes.
- **Aproveitamento** é quanto da resistência o pilar usa. Acima de 1,00, não atende.
- **ρ** é a taxa de armadura. Acima de 4 %, não sobra lugar para a emenda.

> Exemplo: o P2 chega ao Térreo com Nd = 38,8 tf. Dividido por 1,4 dá 27,7 tf, a mesma carga que a S2 recebe na tabela das sapatas. A armadura mínima é 0,4 % de 20 × 40 cm, ou 3,2 cm². Quatro barras de 12,5 mm somam 4,91 cm²: é o menor arranjo, uma barra em cada canto.

O aproveitamento do P1 cresce para cima: 0,27 no Térreo e 0,51 na Cobertura. Não é engano. No topo há pouca carga vertical, e o momento da viga pesa mais.

## Fundações

{onde:dimensionamento.fundacoes.resultados} mostra sapatas e blocos. Selecione uma linha para ler as verificações, combinação por combinação.

![Sapatas do sobrado](dim_sapatas.png)

- **σ máx / σadm** já inclui o peso da sapata e da terra, e o momento do pilar.
- Em **Cortante**, «Não verificado» aparece nas sapatas rígidas. Nelas quem decide é a compressão junto ao pilar, na coluna **Punção**.

> Exemplo: a S2 recebe 27,7 tf numa base de 1,30 × 1,50 m: 27,7 / 1,95 = 14,2 tf/m². O concreto da sapata (2,3 tf) e a terra sobre ela (3,6 tf) somam mais 3,0. São **17,2 tf/m²** sem o momento. O programa dá 18,2 na borda mais carregada, e o limite é 20.

Se a tensão passar, aumente a base. Mais altura só aumenta o peso.

## Lajes

As lajes são dimensionadas no Processar. Ainda não há uma janela de resultados só delas: veja o grupo **Lajes** nos relatórios, com a armadura, a flecha e os avisos de cada uma.

## Refazer só uma parte

**Dimensionar**, em Vigas, Pilares e Fundações, refaz só aquele grupo. É útil para comparar critérios sem esperar o resto. Como os outros grupos ficam com o resultado anterior, processe o edifício inteiro antes de emitir.

Os avisos de todos os grupos vão para a mesma lista, a **Central de avisos**, no painel de baixo da tela.
