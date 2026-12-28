## 27/12/2026 — VI.11l7: negativo em faixas na viga de desnível e barra de canto dentro da laje recortada

- Na viga entre maciças em níveis diferentes, cada laje agrupa as linhas da grelha dela em faixas, como o TQS faz (D-4175). Antes o lado inteiro levava o pico.
  Na Cobertura da OBRA-13, a L206 na V206 passa de 34 ø 10 c/12 para 32 ø 6,3 c/12 e 2 ø 10 c/12 junto do pilar. As necessário: 6,22 e 2,38 cm²/m (TQS: 6,17 e 2,39).
- Na laje recortada, a região e as barras da armadura de canto param no outro lado do contorno (D-4176). Na L208 da OBRA-13 saíam nove barras de 2,40 m da laje; o
  negativo de borda já bastava e a armadura de canto sai.
- A armadura que mudava entre duas execuções iguais no Ático da OBRA-6 não se repetiu: 19 execuções isoladas e 3 do global no código atual, e 8 na versão b96a2de, deram as
  mesmas barras. Com ruído de 1e-8 nos momentos, nenhuma barra das maciças das 11 obras remontadas muda. A causa do que foi visto em 26/12 não foi achada; o roteiro
  `tools/bench/estabilidade_armadura_lajes.py` fica para repetir a procura.

Antes e depois nas 11 obras remontadas: mudam a OBRA-1 (L114 e L203), a OBRA-2 (L102, L108 e L113), a OBRA-3 (L301 e L314), a OBRA-6 (L401), a
OBRA-13 (L206 e L208) e a OBRA-14 (L206); nas obras 5, 9, 11, 12 e 15 as barras são iguais. Reprocessar as que mudam e as que têm maciças em desnível. A OBRA-7 tem maciças em desnível no pavimento de lazer e não foi rodada.

Revisão independente: reprovou a primeira versão da armadura de canto (barra além da perna na largura da distribuição e onde o lado do canto acaba antes da
região). Corrigido, com o teste em quatro contornos e nos dois conjuntos de critérios. Aprovado na segunda rodada.

Testes: `tests/test_laje_desnivel_faixas_d4175.py`, `tests/test_laje_macica_canto.py` e `tests/test_laje_macica_recortada_d2914.py`.

Ok visual do Eng. Rodrigo na planta de armadura negativa em 27/12/2026.
