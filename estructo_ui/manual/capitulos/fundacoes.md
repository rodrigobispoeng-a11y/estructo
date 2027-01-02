A fundação se lança na planta em que os pilares nascem. No sobrado do {cap:exemplo_sobrado} é a planta **Fundação**, na cota −1,00 m.

Quase todos os comandos seguem a mesma ordem:

1. Abra o comando. A janela pede as medidas e mostra a prévia.
2. Clique em **Aplicar**.
3. Selecione o pilar na planta e tecle Enter.

O comando termina a cada fundação. Enter de novo abre a mesma janela, já preenchida, para a próxima. As medidas das janelas de sapata, bloco e tubulão são em **metros**. No painel Propriedades e nas janelas de estacas, as seções são em centímetros; a profundidade Df continua em metros.

## Qual fundação usar

| Situação | Comando |
|---|---|
| Solo firme a pouca profundidade | {cmd:fundacoes.sapata} |
| Dois pilares tão próximos que as sapatas se sobrepõem | {cmd:fundacoes.associar_pilares} |
| Pilar encostado na divisa do terreno | {cmd:fundacoes.sapata} do tipo Divisa com {cmd:fundacoes.viga_alavanca} |
| Parede que descarrega direto no solo, ou pilar-parede | {cmd:fundacoes.sapata_corrida} |
| Solo fraco perto da superfície | {cmd:modelagem.fundacao}, o bloco sobre estacas |
| Carga alta e camada firme ao alcance da escavação | {cmd:fundacoes.tubulao} |
| Muro ou baldrame leve | {cmd:fundacoes.estaca_broca} |
| As sapatas cobririam boa parte da área da obra | {cmd:lajes.radier} |

> Nota: o programa não escolhe a fundação. A tensão admissível, a cota de apoio e a carga da estaca vêm da sondagem e do projeto geotécnico.

## Sapata

{onde:fundacoes.sapata}. As medidas são as da janela do {cap:exemplo_sobrado}.

- **Abas iguais** mede da face do pilar à borda, igual nos quatro lados. **B × L** dá o tamanho total, com B na direção do lado b do pilar.
- **h1** é a altura no centro e **h0**, na borda. Com os dois iguais, a sapata é reta.
- Na **Associada**, selecione os dois ou mais pilares antes do Enter. Se um deles fica na divisa, marque **Pilar na divisa**.

Depois de lançar, selecione a sapata e informe σadm e Df no grupo **Solo** do painel Propriedades. Sem esses valores corretos a conferência do solo não diz nada sobre a sua obra.

## Sapata de divisa com viga alavanca

![Sapata de divisa: a linha tracejada é a divisa](fund_divisa.png){w=58}

Na sapata de divisa o pilar fica na borda, e a carga chega fora do centro. A viga alavanca liga essa sapata a outra fundação, que faz o equilíbrio.

1. Lance a sapata do tipo **Divisa** e diga o lado em que fica a divisa.
2. Abra {onde:fundacoes.viga_alavanca}, dê a seção e clique em **Aplicar**.
3. Selecione a sapata de divisa e a do equilíbrio, que pode ser também um pilar. Tecle Enter.

![Viga alavanca VA1 entre a sapata de divisa S4 e a S5](fund_alavanca.png)

> Exemplo: no sobrado, a divisa passa na face esquerda do P4. Apague a S4 e lance no lugar uma sapata de divisa de 1,20 × 1,60 m, com h1 = h0 = 0,60 m, σadm = 20 tf/m² e Df = 1,50 m. Ligue-a à S5 com uma viga de 45 × 60 cm.
>
> O P4 chega com 13,27 tf. O centro da sapata está a 0,60 − 0,10 = 0,50 m do eixo do pilar, e o P5 está a 5,00 m. A reação sob a sapata é 13,27 × 5,00 / (5,00 − 0,50) = **14,74 tf**, e a viga alivia o P5 em 14,74 − 13,27 = 1,47 tf. No solo, a tensão é 14,74 / (1,20 × 1,60) = 7,7 tf/m², mais 3,1 tf/m² do peso da sapata e da terra: 10,8 tf/m², abaixo de 20.

> Atenção: a viga alavanca precisa ter pelo menos a largura do pilar, e o recomendado são 5 cm a mais. Com 25 cm sob o P4, que tem 40 cm nessa direção, o processamento recusa a viga e recomenda 45 cm.

## Sapata corrida

![Dados da sapata corrida sob parede](fund_corrida.png){w=45}

Sob **Parede**, clique nos pontos do eixo e tecle Enter. Três pontos em esquadro fazem uma sapata contínua em L; nos outros casos cada trecho vira uma sapata. Com **Carga das paredes do pavimento de cima** a carga vem das paredes lançadas; desmarcado, digite a carga por metro. Com **Largura pela tensão admissível** o programa calcula B.

Sob **Pilar-parede**, selecione o pilar depois de aplicar. A largura é a que você digitar, e o processamento diz se ela basta.

## Bloco sobre estacas

{onde:modelagem.fundacao}. Escolha o número de estacas e o arranjo, e o bloco se desenha em volta delas.

![Bloco de três estacas de 30 cm](fund_bloco.png){w=62}

- **Espaçamento** conta em diâmetros, de eixo a eixo.
- **Folga de borda** vai da face da estaca à face do bloco. É ela que dá lugar para ancorar as barras.
- **Altura automática** usa a menor altura em que o bloco é rígido.
- **Livre**, no fim da lista de estacas, abre uma tabela para você digitar a posição de cada uma.

> Exemplo: o P5 do sobrado desce com 28,4 tf. A estaca de 30 cm, pelo projeto geotécnico, resiste a 12 tf. São 28,4 / 12 = 2,4, então **três estacas**.
>
> Apague a S5 e lance o bloco com 3 estacas, diâmetro 0,30 m e folga de borda 0,35 m. A altura automática dá 65 cm e o bloco pesa 4,3 tf. Cada estaca recebe (28,4 + 4,3) / 3 = **10,9 tf**. O relatório mostra **R máx = 11,3 tf**, porque o pilar chega também com um pequeno momento. Fica abaixo de 12.
>
> Com a folga padrão de 0,15 m, o mesmo bloco não passa: a mensagem BLO-06 diz que falta comprimento para ancorar os tirantes. Aumentar a altura não resolve; aumentar a folga, sim.

![Bloco B1 sob o P5 e as cinco sapatas restantes](fund_bloco_planta.png)

> Atenção: a janela do bloco não pede a carga admissível da estaca. O relatório avisa «carga na estaca não verificada» e mostra R máx. Compare esse valor com o do projeto geotécnico.

{cmd:fundacoes.estacas} põe uma estaca a mais num bloco pronto, com um clique dentro dele. O ponto só vale a 3 diâmetros das outras estacas e com a folga até a borda. No bloco com as medidas padrão não sobra lugar: troque o número de estacas em {cmd:fundacoes.alterar}.

## Tubulão

![Dados do tubulão](fund_tubulao.png){w=62}

O desenho acompanha o que você digita e mostra o volume. **A menor com β ≥ 60°** acerta a altura da base para ela trabalhar sem armadura. A profundidade conta da cota da planta: se o terreno estiver mais alto, some a diferença.

## Estaca broca

Abra a planta das vigas baldrame, chame {onde:fundacoes.estaca_broca} e clique sobre a viga. O diâmetro e a profundidade se pedem depois do clique. A profundidade vai do fundo da viga à ponta da broca.

## Radier

O radier é uma laje apoiada no solo.

1. Na planta Fundação, {onde:lajes.radier}. Clique em dois cantos opostos. A espessura vem dos critérios e se muda nas propriedades.
2. Selecione o radier pelo título. No grupo **Base elástica**, informe o **kv do solo** e o **σadm do solo**. Para tirar os dois da sondagem mais próxima, deixe os campos em zero e ponha **kv pelo NSPT** em Sim.
3. Selecione os pilares e mude **Nasce em** para **Laje**, no grupo Plantas do painel.

![Radier de 11 × 6 m sob os seis pilares](fund_radier.png)

> Exemplo: o sobrado sobre um radier de 11,00 × 6,00 m com 40 cm, passando 50 cm dos eixos externos, kv = 2.000 tf/m³ e σadm = 20 tf/m². O edifício pesa 109,5 tf, conta feita no {cap:exemplo_sobrado}, e o radier, 66 × 0,40 × 2,55 = 67,3 tf. A tensão média no solo é 176,8 / 66 = **2,7 tf/m²**. O programa dá até **5,0 tf/m²** na região do pilar mais carregado, porque o radier se deforma e a pressão se concentra ali.

{cmd:dimensionamento.fundacoes.resultados} mostra os mapas da tensão no solo, do recalque e dos momentos do radier.

> Atenção: no radier, o arranque dos pilares sai com comprimento padrão, sem a conta da ancoragem. Por isso o relatório põe todos eles em «Sem dimensionamento», mesmo com a armadura calculada. Confira esse comprimento antes de emitir.

Para apoiar o radier também em estacas, {cmd:lajes.estacas_radier} distribui a malha: número em x e em y, distância do eixo à borda, diâmetro e comprimento. {cmd:lajes.estaca_radier} põe mais uma com um clique.

![Seis estacas distribuídas em malha](fund_estacas_radier.png){w=95}

## Vigas de rigidez

{cmd:fundacoes.vigas_rigidez} acrescenta nervuras a uma sapata reta. Selecione a sapata antes de chamar o comando. **Nos pilares** põe uma viga no eixo de cada pilar. Elas contam quando a sapata é calculada como flexível, na interação solo-estrutura.

## Mudar e conferir

- {cmd:fundacoes.alterar} reabre a janela com as medidas da fundação selecionada, uma por vez. Dois cliques na fundação fazem o mesmo.
- {cmd:fundacoes.cota} põe o topo ou a base das fundações selecionadas na cota que você digitar. Serve para todas de uma vez.
- {cmd:fundacoes.calcular_sapata} e {cmd:fundacoes.calcular_bloco} calculam uma fundação com esforços digitados, sem processar o edifício. Use para testar um tamanho antes de lançar os outros.
- {cmd:fundacoes.importar} traz a sapata de um projeto do SapataCalc para o pilar de mesmo nome. Sapata excêntrica ou de divisa não entra.

Os critérios, como cobrimento, espaçamento mínimo das estacas e folga, ficam em {cmd:projeto.criterios}, no assunto Fundações.
