## 26/12/2026 — PRE.10b3

**Menos tempo e memória no processamento por etapas de montagem.** Não muda cálculo, tela nem prancha.

- As etapas eram calculadas uma depois da outra dentro do processo do pórtico. Agora vão para os processos das grelhas, que ficavam parados, e
  o do pórtico as recebe por arquivo, como as grelhas (RR.25). A etapa só lê do pórtico da estrutura acabada a geometria dos lances, e por isso
  não espera por ele. A etapa que falha dá o mesmo aviso de antes. Sem processo separado para o pórtico (memória curta ou um processo só), segue
  o caminho de antes.
- Memória: os diagramas das vigas das etapas ficam compactados, os pontos da envoltória mínima dos pilares dividem um texto só (vale para
  qualquer obra), e a 2ª ordem guardada não fica com o pórtico da última etapa.
- Medida na nuvem (`tools/bench/etapas_pre_moldado.py 3 2 4 2 3`, 4 núcleos; a máquina varia uns 10 %): duas etapas acrescentavam 29 s ao
  global de 28 s e acrescentam 19 a 20 s; o pico foi de 1,42 para 1,35 GB; os resultados dos pilares, de 156 para 108 MB.
- Testes: `tests/test_etapas_em_processos_pre10b3.py`, com os resultados nos processos comparados aos calculados um a um.

Pendências: a memória que sobra cresce com o número de combinações verificadas nos pilares (as de cada etapa somam às da estrutura acabada). Não
foi medido no notebook nem numa obra grande.
