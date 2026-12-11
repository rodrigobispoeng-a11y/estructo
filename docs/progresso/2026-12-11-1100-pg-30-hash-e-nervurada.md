## 11/12/2026 — PG.30: hash do snapshot por elemento e vazios da nervurada por índice

Sexta fatia da frente «Processamento quase instantâneo» (empilhada no PG.29, #1350, que está no PG.28, #1347).

O que mudou (o mesmo resultado, bit a bit):
- `analitico/contrato._pedaco`: o texto canônico de cada elemento congelado das tuplas grandes fica guardado pela
  identidade dele. O enrijecido, o VTN, a transferência e as grelhas trocam poucos elementos de tuplas com dezenas de
  milhares e o hash refazia o texto de todos. O texto da lista é «[» + os textos dos itens + «]» (separadores
  compactos), o mesmo do `json.dumps` da lista inteira.
- `analitico/grelha.secao_da_laje`: «ao lado de um vazio» da nervurada procura só as bases da célula do ponto
  (`_IndiceBases`, células de 0,5 m) em vez de todas as bases da laje para cada barra.

Medida (OBRA-7, nuvem, um processo, com PG.28 e PG.29): pórtico **601 → 529 s** (main 1292 s). O `repr` do pórtico
resolvido é IGUAL ao da main.

Testes: `tests/test_portico_rapido_pg30.py` (texto igual ao `_texto_canonico_original` com itens guardados e trocados;
índice das bases igual à varredura em pontos sorteados, nas pontas e nas divisas das células) e os testes de hash,
snapshot, grelha nervurada e treliçada.
