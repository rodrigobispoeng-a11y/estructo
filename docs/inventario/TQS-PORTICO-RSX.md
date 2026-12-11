# Resultados do pórtico espacial do TQS: ESPACIAL/FOR<nnnn>.RSX

Sem leitor no repositório (11/12/2026): o formato foi decifrado na VI.10d9g (OBRA-4, TQS V26, pasta privada) para ter
os esforços por barra do pórtico, que a listagem `FOR0001.Lst` não imprime (só «REACOES DOS APOIOS»). Só leitura
(CLAUDE.md, decisão de 22/11/2026), conferido contra o texto como abaixo. Mesma família do `FOR<nnnn>M.RSX` da grelha
(`TQS-GRELHA-RSX.md`), com 6 graus de liberdade.

## Formato

Little-endian, int32 e double IEEE 754. Cabeçalho de 60 bytes (15 int32), na OBRA-4:
`100000, nós 2640, barras 3588, 0, apoios 83, 0, 60, 48, 96, 48, 96, 126720, 344448, 3984, 0`
(índices 7–10: bytes por nó, barra, apoio e um 96 não decifrado; 11–13: tamanho dos blocos de nós, barras e apoios).

Corpo: um bloco por caso, `T = nós·48 + barras·96 + apoios·48`, o caso k (0 = NC1) em `60 + k·T`; o arquivo tem
exatamente `GERAIS n` casos do `.POR` (95 na OBRA-4: os `CASO` e as combinações).

Dentro do caso:
1. nós: 6 doubles por nó, na ordem `NOS` do `.POR` (deslocamentos; não conferidos).
2. barras: 12 doubles por barra, na ordem `BARRAS` do `.POR` (`id noi nof material seção …`), nos eixos locais da
   barra: `N, Vy, Vz, T, My, Mz` no nó inicial e depois no final, nas pontas do trecho deformável (fora dos offsets
   rígidos do `.POR`). Conferido: viga V803 da OBRA-4, barra 842 sem carga no caso 3, (|My_i| + |My_f|)/Vz = 0,438 m =
   comprimento do trecho deformável (0,608 − 0,169 do offset); pilar P904, barra 1037, N = 39,02 tf.
3. apoios: 6 doubles `FX, FY, FZ, MX, MY, MZ` (globais), na ordem das `RESTRICOES` do `.POR`. Conferido: nó 405 da
   OBRA-4 nos casos 2, 3 e 4 igual à «REACOES DOS APOIOS» da listagem (29,34 / 10,12 tf·m …), 2 casas.

Unidades do `.POR` (`GERAIS … TF M`): tf, tf·m, m, característicos por caso.
