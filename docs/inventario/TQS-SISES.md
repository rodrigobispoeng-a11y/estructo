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
| Sapata isolada | malha de barras; retangular | CRV e CRH por nó, borda com metade da área |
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

## Ainda sem confirmar

Os códigos das primeiras linhas do arquivo (método padrão de cada grupo) e a conta exata do CRV da sapata pelo recalque (centro,
média ou canto). Ficam para o SE.9, com os exemplos oficiais processados (`MODSISES`, estaca única e sapatas).
