## 05/12/2026 — IU.F7 visualizador de esforços sem travar a tela

Pedido do Eng. Rodrigo (04/12/2026): interface extremamente fluida, janela de andamento no que demora.

- Medido no edifício do Eng. Rodrigo (269 barras, 10 casos, 78 combinações): o vigia de travamento achou a tela
  presa 7,9 s em `VisualizadorEsforcos.redesenhar`. Cada troca de combinação ou de grandeza criava um avaliador novo
  e recalculava os esforços de todos os casos em todas as estações, e as cargas locais de cada barra eram refeitas
  em cada estação.
- `combinacoes._cargas_locais`: guardadas no índice do snapshot por (barra, caso, eixos, L), em tuplas.
- `visualizador_esforcos.avaliador(snap, resultados)` e `cena(..., avaliador=)`: a janela guarda um avaliador por
  modelo; o avaliador guarda os esforços e as translações dos casos por estação num dicionário só.
- A primeira cena de cada família (esforços ou deslocamentos, por discretização) vai para o segundo plano com a janela
  de andamento «Calculando os diagramas nas estações».
- Resultado: envoltória Mz 3,9 → 1,2 s (em segundo plano), troca para My 4,2 → 0,3 s, ELU1 0,76 → 0,06 s; maior
  trava medida pelo vigia 7,9 → 0,45 s. Diagramas idênticos bit a bit à main (pickle das cenas comparado; o `sum()`
  foi mantido porque desde o Python 3.12 ele é compensado e um «+=» mudaria o último dígito).
- Teste: `tests/test_visualizador_esforcos_rapido_05_12.py` (cena reusada = cena do zero, exata; oráculo do balanço).
- Sem mudança de desenho nem de número: pode mesclar sem o ok visual (regra 10).
