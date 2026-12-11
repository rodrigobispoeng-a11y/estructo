## 11/12/2026 — PG.27: plantas de lajes em paralelo com os outros tipos do detalhamento

Terceira fatia da frente «Processamento quase instantâneo» (empilhada no PG.26, #1330, que está no PG.25, #1328).
Depois do PG.25/26, o detalhamento da OBRA-3 era pilares 11,5 s + lajes 30 s, um tipo depois do outro, e as lajes de
cada pavimento uma depois da outra (Cobertura 17 s, Hall 6,8 s, Superior 5 s).

O que mudou:
- `aplicacoes/laje_desenho.py`: `encomendar(edificio, grelhas, executor)` manda aos processos de trabalho as plantas de
  cada pavimento com a grelha já resolvida (`_pavimento_no_processo`: o mesmo corpo de `documentos` para um
  pavimento); dentro de `encomendadas(...)`, `documentos` pega a planta pronta no lugar dela, na ordem dos
  pavimentos, só se a grelha for a mesma da encomenda (senão refaz aqui).
- `execucao_global._detalhar`: com processos e lajes, abre os processos (com o projeto, `iniciar_processo`) no começo
  do passo e faz as encomendas; os outros tipos saem no principal ao mesmo tempo; a tração das barras dos pilares
  (PG.25) vai aos mesmos processos (`guardar_tracionadas(..., executor=)`).

Medida (OBRA-3, passo de detalhamento sobre o mesmo pickle do global, 3 processos, nuvem 4 CPUs): main 111–116 s,
PG.25 + PG.26 48 s, com PG.27 **24 s**. Texto IGUAL à main (endereços, uuid, ids e hashes normalizados) dos 174
detalhes, dos avisos, das lajes calculadas (`ResultadoGlobal.lajes`, relatórios) e do edifício inteiro depois do passo.

Testes: `tests/test_lajes_paralelo_pg27.py` (plantas e lajes calculadas encomendadas iguais às feitas em série;
encomenda de outra grelha não vale) e os testes de lajes, global e detalhamento (todos passaram).
