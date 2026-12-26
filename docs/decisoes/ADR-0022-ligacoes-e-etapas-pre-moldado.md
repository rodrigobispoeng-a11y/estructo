# ADR-0022 — Ligações e etapas de montagem do edifício pré-moldado (PRE.6, PRE.7, PRE.9 e PRE.10)

Estado: Adotado pela regra 21 do projeto (padrão igual ao do TQS dispensa consulta; Eng. Rodrigo, 23/12/2026) | Data: 24/12/2026 | Gate: frente PRE (antes do código da PRE.6)

## Problema

A viga pré-moldada nasce biapoiada: carrega o próprio peso, a laje e a capa ainda fresca com as pontas livres para girar. Só depois da solidarização a ligação transmite
momento, e só para as cargas que vêm depois. Hoje o Estructo calcula tudo num modelo só, com as pontas contínuas em todas as cargas. Falta decidir:

1. com que ligação entra cada carga;
2. de onde vem o grau de engaste da ligação solidarizada;
3. onde a reação entra no pilar;
4. como tratar as etapas de montagem e somar os resultados.

**Tamanho do erro** (viga de 8 m, 20 kN/m antes e 15 kN/m depois da solidarização, fator 0,70 nas duas pontas, pilares sem giro; momento de apoio = 3f/(2 + f)·qL²/12):

| Modelo | Negativo no apoio | Positivo no vão |
|---|---|---|
| Peso próprio articulado, resto com a ligação | 62 kN·m | 218 kN·m |
| Tudo com a ligação | 145 kN·m | 135 kN·m |

O modelo único daria 38 % a menos de momento positivo, contra a segurança.

## Alternativas consideradas

**A. Como o TQS PREO (recomendada).** O peso próprio, com a capa, vai com as vigas articuladas; os outros casos, com o fator de engaste da ligação; os casos se somam. Cada etapa é
um modelo independente do edifício parcial, e as peças são dimensionadas pela envoltória das etapas e da estrutura acabada. O αR da NBR 9062 entra como apoio ao projetista: calcula o fator e
classifica a ligação.

**B. αR da norma como padrão, em ciclo com o aço.** O programa tira o engaste da armadura negativa calculada, refaz a análise e repete até convergir. Mais automático, mas o resultado muda a cada
ajuste de armadura, pode não convergir, custa várias análises por etapa e não tem par no TQS para validar.

**C. Montagem acumulada.** Uma análise só, que segue a obra: cada etapa soma o acréscimo de esforço ao que ficou preso na anterior. Representa melhor a redistribuição e os deslocamentos, mas exige a data de
cada operação, a fluência e a retração, não aceita envoltória simples e também não tem par no TQS.

## Evidências

- **TQS** (docs.tqs.com.br, 3734, 3735, 3736, 3738 e 3479, lidos em 24/12/2026): peso próprio articulado e soma linear, inclusive no P-Δ de dois passos; percentual opcional do peso próprio com o modelo
  engastado; viga não solidarizada articulada em tudo; viga solidarizada com o fator dos critérios ou o imposto na ligação; barra rígida do eixo do pilar ao ponto de apoio, a 0,6667 do
  consolo; um modelo por etapa; tabela região × etapa com «construída até» e «solidarizada até», −1 para nenhuma; γf das etapas 1,20; envoltória das armaduras.
- **Obra do escritório feita no PREO** (memorial, material privado): engaste padrão 0 na vertical e na lateral, 0,6667 no consolo, P-Δ em dois passos.
- **NBR 9062:2017** (ficha, seção 3): exige verificar todas as fases com as ligações como estão em cada uma (5.1.2.3 b)); dá Rsec e αR (5.1.2.7, 5.1.2.10).
- **No programa já existem:** a mola de engaste por ponta, conferida com o TQS (D-2290); um conjunto de rigidez por caso de carga; a soma de casos resolvidos em conjuntos diferentes (D-191); o P-Δ em dois
  passos (ADR-0015).
- **αR não é o fator do TQS** (D-2783). Exemplo: ligação de bainha com almofada (tipologia 1), 4 ø20, d = 55 cm, La = 15 cm, viga 30 × 60 C40, L = 8,00 m e Lef = 7,70 m. Rsec = 0,75·As·Es·d²/(25φ + La) =
  92,1 MN·m/rad; αR = 0,71 (semirrígida); fator na barra do pórtico = 0,59.

## Restrições

- O edifício moldado no local não muda: mesmos resultados e mesma assinatura.
- Padrão igual ao do TQS (regra 21); o que ficar contra a norma vai para «Rever pela norma».
- Nada de resultado sem oráculo; a comparação com o TQS depende do EST-PRE-01 (PRE.2, no notebook).

## Escolha: A

**1. Ligação por carga (PRE.6)**

- Viga **solidarizada**: no caso do peso próprio (peça, laje e capa), pontas articuladas; nos outros casos, o fator f da ponta. Dois conjuntos de rigidez no mesmo modelo, casos somados.
- Viga **não solidarizada**: articulada em todos os casos. Solidarizada é a que tem capa ou a marcada como tal (ligação fixada sem capa, como no TQS).
- Percentual do peso próprio com a ligação engastada: critério, padrão 0 (fica para depois da PRE.6a, D-2836).
- Balanço de viga pré-moldada precisa da marca «solidarizado na montagem»; sem ela, seria mecanismo, e a consistência impede o processamento.
- A regra vale igual no pórtico e na grelha. A articulação é na flexão vertical; a lateral tem fator próprio, também 0 no padrão.
- A viga moldada no local do mesmo edifício segue como hoje.

**2. Grau de engaste**

- Padrão do edifício: **0 (articulada)**, em critério. Quem quer continuidade informa o fator no edifício ou na ponta da viga, pelo comando «Articular um trecho», que já existe.
- **Calculadora da ligação** na ponta da viga: escolhe uma das seis tipologias da NBR 9062 (5.1.2.10), lê ou recebe a armadura negativa e dá Rsec, αR, classe, My,lim e o fator f. O usuário aplica; o programa não
  refaz o ciclo sozinho. Se a armadura mudar depois, a Central avisa que o fator ficou velho.
- Verificação: MSd,rig ≤ My,lim na semirrígida e ≤ 0,85·My,lim na rígida. Fora disso, aviso na Central. Fator digitado sem tipologia sai como «não justificado pela NBR 9062».
- Ligação sem armadura negativa atravessando o pilar e fator maior que 0: aviso.

**3. Ponto de apoio**

- Barra rígida do eixo do pilar até 0,6667 do comprimento do consolo, a partir da face; a viga começa ali. No topo do pilar, o centro da área de apoio. Na aba de viga L ou T invertida, 0,6667 da aba: a excentricidade
  vira torção na viga que recebe. Critério para o 0,6667.
- «A estrutura solidarizada apoia no consolo»: sim, no padrão. É o lado que dá mais momento no pilar; o valor de fábrica do TQS não está na documentação (D-2835).
  **Trocado em 25/12/2026 (D-2975):** não, no padrão, que é o valor de fábrica do TQS. Depois da solidarização, o vão da viga vai até o pilar.

**4. Etapas (PRE.9 e PRE.10)**

- Tabela região × etapa: montada até o piso e solidarizada até o piso. Elemento sem região entra em todas. Sugestão inicial da NBR 9062 (11.2.2): até dois pavimentos ou 12 m sem solidarizar.
- Cada etapa é **deduzida** do edifício, sem cópia dos dados: só os elementos montados, com a ligação daquele momento, no seu próprio pórtico e grelhas. A estrutura acabada é a última.
- Cargas da etapa: só o peso próprio no padrão, como no TQS; percentual de permanente, variável, vento, temperatura e retração e o desaprumo informados por etapa. Etapa sem vento nem desaprumo
  sai com o aviso de que a estabilidade dela não foi conferida.
- γf das etapas 1,20 em critério. A NBR 8681 pede 1,25 para a capa moldada no local: vai para «Rever pela norma».
- Estabilidade em cada etapa, por γz ou P-Δ, com as ligações dela (PRE.7).
- **Dimensionamento** pela envoltória da estrutura acabada e das etapas. Os esforços de uma etapa **não** se somam aos de outra. A memória diz qual etapa governou.
- Os critérios são os do edifício, não uma cópia por etapa; o fator de engaste e as cargas mudam por etapa.

## Consequências

- PRE.6 em fatias: (a) peso próprio articulado e fator no pórtico, na grelha e na transferência; (b) barra rígida no consolo e na aba; (c) calculadora da ligação e avisos; (d) seção, capa e fck da peça na análise.
- O pórtico resolve uma matriz a mais (o conjunto do peso próprio). Cada etapa custa perto de um processamento do edifício parcial; tempo e memória são medidos na PRE.10.
- Com o padrão 0, todo pré-moldado sem fator informado depende dos pilares engastados na base: a PRE.7 avisa.
- Ligações, vigas e pilares do pré-moldado já processados mudam de resultado e pedem novo processamento.
- Enquanto o EST-PRE-01 não rodar no TQS, a paridade não é declarada.

**Oráculos da PRE.6:** viga biapoiada (qL²/8 no peso próprio) somada à viga com engaste elástico (3f/(2 + f)·qL²/12), caso da tabela acima; pilar em balanço com a reação a 0,6667 do consolo (M = R·e, à mão); Rsec e αR do
exemplo acima, à mão; pórtico plano de um vão com pilares flexíveis, pela rigidez direta escrita no teste.

## Condição de revisão

Rever se o EST-PRE-01 mostrar regra diferente no TQS, se a comparação pedir a montagem acumulada (alternativa C) para obra alta, ou na segunda entrega (protensão), em que a fluência redistribui momento.
