## 13/12/2026 — PG.52 Arranjos do lance em paralelo e uniformização sem espera (G2)

Item G2 do 2º diagnóstico de desempenho (ordem do Eng. Rodrigo em 12/12: G1 → G3 → G2). Linha do tempo dos pilares
da OBRA-3 R02 (3 processos, nuvem, pickle do pórtico, sem perfilador): 95,4 s, com o 1º passo pronto aos 46 s em
dois processos e o P20 (lance esbelto, λ > 90, método geral refeito em cada arranjo, D-1842) sozinho até os 81 s; a
uniformização só começava depois dele.

- G2a (`dimensionamento.dimensionar_pilares`): a uniformização de cada pilar vai aos processos assim que os lances
  DELE ficam prontos (antes, depois do último lance do edifício). Mesma chamada, mesmos lances. 95,4 → 88,9 s.
- G2b (`pilares/ajuda_arranjos.py`): o processo que roda um lance cujas seções dependem da armadura publica os
  arranjos que ainda vai avaliar; os processos sem tarefa («ajudantes», tarefas do mesmo `ProcessPoolExecutor`, que
  saem quando há tarefa real na fila) avaliam os seguintes e devolvem o que o PG.22 guarda de cada um (motivo da
  recusa, ou aproveitamentos e seções do que passa). O dono percorre o catálogo na ORDEM ORIGINAL; cada arranjo é
  avaliado por um processo só (reserva no gerente); enquanto espera um arranjo reservado por um ajudante, o dono
  avalia os seguintes ainda livres. Erro no ajudante = o dono avalia (na dúvida, recalcula). Fora do caso (seções
  fixas, N-M-1/r, prévia das faixas do pilar-parede) nada muda. 88,9 → 68,4 s; P20 40,5 → 26,5 s.
- `arranjos.menor_arranjo`: a preparação e o `avaliar` passam para `_preparar` (o ajudante refaz a mesma avaliação
  só com os argumentos); o laço para `_percorrer`; `valor_guardado` é o valor do PG.22.

Resultado idêntico: sha dos pilares 7f9eb7b4f4c6 nas três medidas (base, G2a, G2a+G2b).

Testes: `tests/test_pilar_arranjos_paralelo_g2.py` (oráculo = a mesma busca em série: ajudantes reais em fios,
ajudante que só devolve erro, filtro da uniformização, sem canal nada muda, `dimensionar_pilares` em 2 processos com
um pilar esbelto igual ao serial).

Pendências: o P20 ainda entra na fila aos 40 s (o PG.5 só antecipa as seções não retangulares); mandar antes os
lances esbeltos encurtaria mais a cauda. A seção poligonal (`menor_arranjo_poligonal`) não tem memória do PG.22 nem
ajudantes.
