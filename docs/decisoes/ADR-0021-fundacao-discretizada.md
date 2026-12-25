# ADR-0021 — Fundação discretizada no pórtico
Estado: Proposto; em uso pela regra 21 do Eng. Rodrigo (23/12/2026: o que tem padrão igual ao do TQS entra sem consulta), à espera
da conferência final | Data: 24/12/2026 | Gate: SE.3

## Problema
O SISEs junta estacas, tubulões, blocos e sapatas ao pórtico do edifício, com as molas do solo, e refaz o global em dois modelos
(molas mínimas e máximas). O pórtico do Estructo só tem molas independentes na base (P.12e6) e não dá os esforços das estacas.

## Alternativas consideradas
1. **Subestrutura condensada**: a fundação de cada apoio é montada à parte (fustes com um nó por metro, bloco rígido, molas) e
   condensada numa rigidez 6 × 6, com os termos acoplados, no nó da base. Resolvido o pórtico, os deslocamentos do nó voltam à
   subestrutura e dão os esforços e os recalques de cada estaca.
2. Barras e nós das estacas no próprio pórtico: o mesmo resultado, com milhares de nós a mais e efeito em todo leitor do contrato
   (desenho, visualizador, relatórios, estabilidade).
3. Só as molas diagonais de hoje: perde o acoplamento entre força horizontal e giro, e não dá os esforços das estacas.

## Escolha proposta
Alternativa 1. A condensação estática é exata no meio linear: o edifício responde como se as barras estivessem nele. O nó da base
recebe a matriz pela regra de mola de coeficientes acoplados que o contrato já tem (D-183).
- Critério próprio, desligado por padrão. Desligado, nada muda.
- Dois processamentos, com as molas mínimas e as máximas; valem a envoltória e, para o γz e os deslocamentos, o pior.
- Bloco flexível: feito na SE.3c (24/12/2026), com a malha condensada junto das estacas no mesmo nó da base (D-2880).
- Sapata em malha: feita na SE.3f1 (24/12/2026), com um nó de ligação por pilar e os termos cruzados entre eles no vínculo (D-2882).
- Vigas de rigidez e bloco flexível com vários pilares entram depois, do mesmo modo.
- O radier continua na laje sobre base elástica (Modelo VI).

## Consequências
- O tempo do global quase não muda por modelo, e dobra com os dois.
- As cargas aplicadas na fundação (peso das estacas e do bloco, empuxo no fuste) precisam entrar como forças equivalentes no nó.
- A não linearidade do solo e a tração da estaca pedem novo cálculo das molas com as reações obtidas (o ciclo do SISEs).

## Condição de revisão
Diferença acima da tolerância no SE.9, ou interação entre blocos vizinhos que não caiba na matriz de cada apoio.
