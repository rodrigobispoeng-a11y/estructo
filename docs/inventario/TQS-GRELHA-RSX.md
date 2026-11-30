# Resultados da grelha do TQS: FOR<nnnn>M.RSX

Leitor: `estructo/tqs/rsx_grelha.py` (só leitura). Testes: `tests/test_tqs_rsx_grelha.py`, com arquivos sintéticos
(nenhuma saída do TQS no repositório). Decifrado pela ponte TQS × Estructo no TQS V26 em 29/11/2026; com ele a rodada
não precisa ligar a listagem de esforços nas barras (linhas 23 e 24 do CRITGRE).

## Formato

Little-endian, int32 e double IEEE 754, sem prefixo de tamanho nem preenchimento.

Cabeçalho de 60 bytes (15 int32):

| índice | valor no Tipo do EST-TESTE-VALIDACAO | significado |
|---|---|---|
| 0 | 100000 | assinatura ou versão (não decifrado) |
| 1 | 2427 | nós (`NOS` do .GRE) |
| 2 | 4192 | barras (`BARRAS` do .GRE) |
| 4 | 47 | apoios (`RESTRICOES` do .GRE) |
| 6 | 60 | tamanho do cabeçalho |
| 7, 8, 9 | 24, 48, 24 | bytes por nó, barra e apoio |
| 11, 12, 13 | 58248, 201216, 1128 | tamanho dos blocos de nós, barras e apoios (o leitor confere os produtos) |
| 3, 5, 10, 14 | 0, 1, 96, 0 | não decifrados |

Corpo: um bloco por caso, `T = nós·24 + barras·48 + apoios·24` bytes, o caso k em `60 + k·T`; resto zero obrigatório.
Ordem dos casos = a da listagem: os `CASO` do .GRE (NC1…) e depois os `COMBIN` (CB1…). O `ENVOLT` não é gravado.

Dentro do caso:
1. nós: 3 doubles por nó, ordem 1…N do .GRE: rotação X (rad), rotação Y (rad) e translação Z (m; a listagem imprime em
   cm, 100 × RSX).
2. barras: 6 doubles `Mx_i, My_i, Fz_i, Mx_f, My_f, Fz_f` (torção, flexão, cortante; nó inicial e final do .GRE),
   registro i = barra id i do .GRE. Momento ao longo da barra: M(noi) = My_i, M(nof) = −My_f, positivo traciona embaixo.
3. apoios: 3 doubles `MX, MY, FZ`, na ordem das RESTRICOES do .GRE.

Unidades do .GRE (`GRELHA TF M`): tf, tf·m, m, característicos por caso, sem γf. Conversão para kN pelo fator do
caso (D-17, 9,80665), explícito em `em_kn`.

## Ligação com o .GRE

Texto cp1252 na mesma pasta e com o mesmo nome: `NOS n` (id x y, m), `SECOES`, `BARRAS n` (id noi nof ? material
seção …), `RESTRICOES n` (nó …), `CASO` e `COMBIN` com o título na linha seguinte. `ligar` recusa RSX e .GRE de rodadas
diferentes (quantidades), lacunas na numeração das barras e número de casos diferente.

## Conferências

- Barras (ponte, notebook): Exemplo 3D, Tipo, FOR0004M, 3072 barras × 6 valores × 9 casos contra «ESFORCOS NAS BARRAS
  (tf m)» da listagem com as barras ligadas: diferença máxima 0,005 (meia unidade da 2.ª casa impressa).
- Apoios (nuvem, 29/11/2026): EST-TESTE-VALIDACAO, Tipo (FOR0006M, 47 apoios) e Piso 1 (FOR0003M, 32 apoios), 9
  casos contra «REACOES DOS APOIOS (tf m)» da listagem: diferença máxima 0,005 em todos. Σ FZ do NC1 do Tipo 171,109 ×
  171,11 da listagem. CB3 e CB5 coincidem (ambos PP + PERM + 0,6 ACID).
- Nós (ponte, notebook, 29/11/2026): Exemplo 3D, Tipo, FOR0004M, 9 casos contra «DESLOCAMENTOS» da listagem com as
  barras ligadas: diferença máxima 0,00005 (meia unidade da 4.ª casa). A listagem só imprime de 1006 a 1046 nós por
  caso (ids até 1054) dos 1791; os demais não têm texto para conferir.
- Não conferidos: a grelha não linear e o pórtico.
