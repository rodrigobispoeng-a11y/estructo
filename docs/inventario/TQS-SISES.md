# SISEs do TQS: o que ele faz e onde está

Lido em 24/12/2026 na documentação pública (docs.tqs.com.br, páginas 3139, 3314, 3449, 3451, 3453, 3459, 3940, 3941, 630327709 e
849760831) e nos arquivos de texto da instalação V25 do notebook (`SUPORTE\SISE\CRITSISE.DAT`). Nada do programa é copiado aqui.

## Fluxo

1. O projeto estrutural é processado com a integração ligada e exportado.
2. No SISEs: critérios, sondagens (cada camada associada a uma linha das tabelas), elementos de fundação e processamento do
   modelo conjunto, com dois pórticos: molas mínimas e molas máximas.
3. A fundação discretizada volta ao pórtico do edifício, com um fator próprio, e o global é refeito.

## Elementos

| Elemento | Modelo | Molas |
|---|---|---|
| Sapata isolada | malha de barras; retangular; pilar ligado a todos os nós na rígida (D-2882) | CRV e CRH por nó, borda com metade da área |
| Sapata associada e radier | regiões retangulares com altura própria, com ou sem pilar | idem |
| Bloco sobre estacas | rígido, ou flexível em malha (retangular) | nas estacas, a cada metro e na ponta |
| Estaca | barra vertical ou inclinada; topo articulado ou engastado | vertical no fuste e na ponta, ou só na ponta; horizontal no fuste |
| Tubulão | sempre rígido; fuste e base circulares; um pilar | base e fuste |
| Radier estaqueado | laje sobre base elástica no Modelo VI, com estacas inseridas | base elástica nos nós da laje e molas das estacas |

## Padrões de fábrica do arquivo de critérios

- Sondagem: média ponderada das duas mais próximas. Capacidade de carga e CRV: ponta e fuste. Efeito de grupo entre blocos: ligado.
- Fatores sobre CRV e CRH (mínimo, máximo e fator de transferência): todos 1,0.
- CRV por tipo de solo, 15 linhas; CRV por tensão admissível, de 0,25 a 4,00 kgf/cm²; K30 de Terzaghi e de outros autores.
- Recalque: E = α·K·N (Teixeira e Godoy) e 3·K·N (Schmertmann); ν de 0,30 nas argilas e siltes e 0,35 nas areias.
- Aoki e Velloso: 15 solos (K e α) e F1/F2 por tipo: hélice contínua 3,0 e 3,8; Strauss 4,2 e 3,9; raiz 2,2 e 2,4; broca 3,0 e
  6,0. São os de Monteiro (1997) em parte: diferem dos do FundaCalc, usados no Estructo (D-2792).
- Coeficiente global de segurança 2,0; NSPT limitado entre 3 e 99.

## Conferido nos exemplos (SE.9, 24/12/2026)

- Bloco flexível (exemplo de três estacas, 11 × 11 divisões): grelha de barras com a largura da faixa, metade no bordo, e a altura do bloco; torção ÷ 4;
  G = 0,4·E; pilar e estacas ligados por braços muito rígidos aos nós dentro da seção; até 12 estacas; divisões dadas pelo usuário (D-2880).
- Várias sondagens: média ponderada pelo inverso da distância; na estaca, das grandezas do solo de cada metro.
- Estaca: Aoki e Velloso com o NSPT do próprio metro no atrito e na ponta; a carga desce pelo atrito primeiro; recalque da ponta por Mindlin até o
  indeslocável da sondagem; E pela faixa do NSPT da leitura no fim de cada camada; encurtamento do fuste somado.
- Ponta em carga: recebe o que passa da resistência lateral, em 6 anéis de áreas iguais. Acima da ruptura, a carga é cortada e o recalque, aumentado.
- CRV da sapata pelo recalque: centro da área flexível, camadas de 1 m contadas da base até o fim da sondagem, média dos CRV dos furos.
- Método do CRV da sapata no `CRITSISE.DAT`, primeira das três linhas parecidas: campo 1 = 1 valores padronizados (campo 2: tipo de solo, SPT ou
  tensão), 2 placa, 3 recalque (campo 6: 1 valor típico, 2 Schmertmann, 3 Teixeira e Godoy, 4 Schultze e Sherif, 5 Parry, 6 Boussinesq, 7 Rausch,
  8 e 9 edométrico).
- CRV do nó: a força que ele passa ao solo ÷ o recalque dele. CRH: n_h·z·diâmetro·1 m, z a partir da cabeça.
- Sapata e tubulão: por padrão, tensão básica do solo (com a largura, na areia; no tubulão, a do quadrado de mesma área) e a tabela de CRV por
  tensão. CRH da sapata igual ao CRV.
- Capacidade da base: Terzaghi e Vesic com FS 3, tensões básicas e N/5 (sapata) ou N/4 (tubulão), lado a lado.
- Efeito de grupo: soma o recalque das estacas dos outros blocos.
- Radier estaqueado: a força da mola é só o peso próprio do radier ÷ estacas, e não muda depois do global; com o efeito de grupo ligado o recalque do
  solo sai zero; CRV do solo por tipo de solo, igual em todos os nós. Agregado ao pórtico, soma com a laje do modelador se ela também tiver base
  elástica: deixar essa laje sem peso e sem molas. O editor de sondagem troca E e ν da primeira camada pelo código do padrão ao gravar.

## Rodar sem a tela

1. Descompactar o exemplo numa pasta própria e criar um edifício novo pelo programa; copiar para ele só os dados da pasta da infraestrutura:
   o arquivo do edifício guarda o caminho antigo.
2. Escolher o edifício pelo arquivo de comandos e abrir o programa, que inicia na pasta do SISEs.
3. Mandar os comandos do menu por mensagem do Windows à janela principal e fechar as caixas dos editores do mesmo modo.
4. Sondagem de versão antiga: abrir e salvar no editor. Arquivo auxiliar vazio (`SDELTA.DAT`) derruba os editores: apagar.

## No Estructo (SE.7b)

A aba «Fundações e solo» da janela da interação reúne o que no SISEs fica nos editores de sapatas, estacas, tubulões e sondagens: a lista das fundações, a sondagem de
cada uma (D-2890) e a linha das tabelas de coeficientes por camada (D-2891).

SE.7e: como no editor de sondagens do SISEs, a camada tem linhas separadas para sapatas, tubulões e estacas; nas estacas, também o solo de Aoki e Velloso, que
muda a capacidade de carga (D-2892). O que o SISEs tem a mais no mesmo painel: atrito, coesão e peso específico da camada para Terzaghi e Vesic, os outros
métodos de capacidade de carga das estacas e a mola horizontal própria da sapata.
