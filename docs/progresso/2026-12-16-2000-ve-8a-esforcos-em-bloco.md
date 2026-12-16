## 16/12/2026 — VE.8a: esforços dos casos na 1ª abertura do visualizador em vetores (OBRA-7, mesmos números)

Pedido do Eng. Rodrigo (16/12, 12h53 Cuiabá): «continue cortando tempos do visualizador até atingirmos metas que tornem
a manipulação e controles da vista quase instantâneos».

Abrir o pórtico da OBRA-7 calcula os esforços dos 4 casos em todas as 94 mil estações (`cm.esforcos_em_bloco`, VE.6).
Medido linha a linha, metade do tempo era montar as cargas locais em Python (`_local`, 240 mil chamadas: as vigas têm
até 190 cargas concentradas por caso) e um terço eram as ~100 rodadas de máscaras, cada uma sobre todas as estações
das barras com a j-ésima carga.

O que mudou (`estructo/analitico/combinacoes.py`):
- `_soma_python`: o `sum()` do Python (CPython 3.12+) em vetor: 0 + 1º termo (tira o sinal do zero), Neumaier nos
  seguintes, a correção no fim só se não nula e finita. `_locais_em_bloco`: o `_local` de todas as cargas de um caso
  de uma vez, os três produtos na mesma ordem.
- Cada rodada toca só as estações que a carga alcança (antes, `np.where` sobre todas): as mesmas contas na mesma ordem.
- Eixos ou cargas fora de float do Python (numpy, onde o `sum()` não compensa) vão pelo caminho barra a barra.

Medida (nuvem, resultados do global guardados; base = ramo do VE.6):

| | antes | depois |
|---|---|---|
| `esforcos_em_bloco`, 13 casos (pórtico e grelhas 04 e 06) | 3,9 s | 1,7 s |
| Abrir o pórtico até o 1º quadro | 8,7 s | 7,0 s |
| Abrir a grelha 04-TÉRREO | 2,5 s | 1,9 s |
| Abrir a grelha 06-LAZER | 4,0 s | 3,0 s |

Igualdade: 8,3 milhões de valores dos 13 casos bit a bit iguais ao VE.6 (com o sinal do zero);
`tools/bench/igual_diagramas.py` na OBRA-7 (360 casos de diagramas, base × ramo): iguais. Testes novos em
`tests/test_ve_visualizador_rapido.py` (`sum()` em vetor contra o próprio `sum()`; cargas numpy pelo caminho barra a
barra contra `esforcos_na_estacao`).

Pendente: VE.8b (cena física só quando o Modelo 3D pede; o 1º quadro do pórtico hoje espera ~5 s por ela, e ela
também decide o enquadramento da 1ª abertura, diferente do de trocar de modelo), VE.9.
