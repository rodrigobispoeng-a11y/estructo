## 13/12/2026 — IU.F79 Cortes rebatidos guardados pelo valor

3º ranking de desempenho (13/12), item 2: na Cobertura da OBRA-3 R02, todo comando do modelador refazia as 17 seções
rebatidas da planta (`corte_rebatido.secoes_do_pavimento`), cada uma com os sólidos de todas as lajes e as cubetas
(238 `solidos_da_laje_na_vista` e 23.766 `contorno_da_cubeta` por comando), embora nada disso dependa do pilar movido.

O que mudou:
- `secoes_do_pavimento`: os prismas de cada viga e laje ficam guardados (`MemoPeloValor`, lugar = planta e elemento)
  pelo valor do que a conta lê: a assinatura do elemento, os campos simples das plantas (`escalares_das_plantas`, que
  dão as ocorrências e as cotas), os níveis auxiliares da planta e, na laje, as aberturas dela. As seções de cada corte
  ficam guardadas pelos prismas que recebe (lugar = planta, a, b e tipo) e pela cota. Devolve uma lista nova.

Igualdade (oráculo: a conta refeita do zero, memórias vazias):
- `tests/test_corte_rebatido_memo.py`: viga movida e mais alta, laje mais grossa e rebaixada, abertura nova, nível
  auxiliar e desnível dele, cota e repetições da planta, viga apagada e devolvida; pilar movido não refaz nada. Conferido
  que o teste reprova sem os níveis ou sem as aberturas na chave.
- Roteiro privado (DESEMPENHO/iu-f79): comandos sorteados (grip, mover, apagar vigas, mover pilares) com desfazer e
  refazer, cortes da obra e 4 sintéticos por planta (local e completo): OBRA-3 R02 10.619 conferências, OBRA-1 6.253,
  OBRA-2 1.740, 0 diferenças.

Resultado (nuvem, xvfb, só planta, P50 / P95 até o quadro, OBRA-3 R02 Cobertura):

| Comando | Antes | Depois |
|---|---|---|
| mover pilar 5 cm | 357 / 401 | 107 / 130 |
| Ctrl+Z | 338 / 363 | 105 / 122 |
| mover viga 5 cm | 348 / 369 | 109 / 121 |
| grip do vértice da viga | 345 / 388 | 123 / 129 |
| apagar viga | 349 / 372 | 114 / 133 |
| apagar laje | 345 / 390 | 101 / 111 |
| lançar pilar | 341 / 373 | 104 / 117 |

Pendências: A.3 (comando antes da pintura) e A.7 (Esc, 1ª visita) do mesmo ranking, na mesma thread.
