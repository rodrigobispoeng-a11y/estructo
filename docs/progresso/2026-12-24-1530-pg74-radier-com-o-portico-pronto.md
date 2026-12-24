## 24/12/2026 — PG.74: o radier usa o pórtico já resolvido

- **Problema:** no notebook (24/12, main c787bfef) o passo «Radier» da OBRA-7 levou 601 s para 2 lajes e fez o pico do global, 10,9 GB no
  processo principal.
- **Causa:** o PG.63 tira o pórtico do processo principal durante os pilares, e o PG.64 fez as fundações lerem antes o que precisam dele. O
  passo do radier entrou no mesmo dia, por outro PR (#2141): recebia o pórtico vazio e resolvia o pórtico inteiro de novo.
- **Correção:** o radier sai dimensionado junto com as ações das outras fundações, com o pórtico ainda na memória e a 2ª ordem dos pilares já
  feita. Se essa conta falhar, o passo relê o pórtico do arquivo, repete e mostra o erro.
- **Medida na nuvem** (`tools/bench/radier_pg74.py`, pórtico da OBRA-7 lido do arquivo, com o perfil ligado): 43 s com a 2ª ordem, 28 s dela, que
  no global já está pronta; os dois radiers levam ~11 s e somam ~60 MB. O notebook e o global completo não foram medidos.
- **Leitura dos tempos:** com o pórtico fora da memória, esses segundos contam no passo dos pilares, e o do radier marca quase zero.
- **Testes:** `test_radier_sem_o_portico_pg74.py`: o mesmo global com o pórtico na memória e fora dela, em Modelo VI, VI com estacas e IV: radiers
  iguais, nenhum pórtico resolvido no processo principal. Falha no código anterior.
- **Revisão independente:** aprovada; dela vieram os casos com estacas e no Modelo IV.
