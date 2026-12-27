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

## Variante de 6 graus por nó (TQS V26.8.42, modelo VI; D-2404, 20/12/2026)

Achada na Cobertura do EST-OP-TRANS-5 (FOR0006M.RSX, 26 904 060 bytes; lida só no notebook, sem cópia no repositório).

- Cabeçalho: índice 5 = 0 (1 no formato de 3 graus); bytes por nó/barra/apoio = 48/96/48; os índices 11 a 13 seguem
  sendo os tamanhos dos blocos (3272 × 48, 5709 × 96, 60 × 48); 38 casos = 12 CASO + 26 COMBIN do .GRE.
- Nó: 6 doubles (dx, dy, dz, rx, ry, rz). Barra: 12 doubles, (Fx, Fy, Fz, Mx, My, Mz) da ponta i e da f, no sistema da
  barra. Apoio: 6 doubles (Fx, Fy, Fz, Mx, My, Mz), na ordem das RESTRICOES.
- Ordem conferida no arquivo inteiro: Fx_i = −Fx_f, Fy_i = −Fy_f e Mx_i = −Mx_f exatos; My_i + My_f + Fz_i·L = 0 e
  Mz_i + Mz_f − Fy_i·L = 0 nas barras sem carga (resíduo ≤ 3,4e−6 tf·m; no caso de vento, todas as 5709); o apoio 1 é
  igual às 6 primeiras posições da barra que nasce nele; soma vertical dos apoios PP + Perm. + Acid. = 186,2 tf contra
  186,6 no caso 1.
- O formato de 3 graus é o subconjunto {Mx, My, Fz}: nó (rx, ry, dz) = posições 3, 4, 2; barra = 3, 4, 2, 9, 10, 8;
  apoio = 3, 4, 2. O sinal segue o do formato de 3 graus pela igualdade apoio = ponta i da barra (força de extremidade
  nos dois); falta só a conferência contra uma listagem de texto da grelha de 6 graus.
- .GRE: a 1.ª linha é «MAXIMOS …» e a 2.ª «ESPAC»; não há linha «GRELHA»; as unidades vêm em «GERAIS <casos> 0 TF M *»,
  depois das RESTRICOES; a restrição traz o nó colado às letras («  965EEEEEE»), 6 molas e, em alguns apoios, 3 campos a
  mais (o último é o ângulo do pilar, em graus).
- Molas e torção no .GRE de 6 graus (25/12/2026, medidas nos deslocamentos e esforços do .RSX da OBRA-4 e do EST-OP-PROTENDIDAS-5VI, só leitura): as
  molas vêm na ordem kx, ky, kz, krx, kry, krz (Cobertura da OBRA-4: kz e os giros medidos iguais ao arquivo). Em `SECOES`, a 2.ª coluna é a inércia à
  flexão (já com 0,3 ou 0,4 no Modelo VI), a 3.ª é a inércia **lateral** h·b³/12, e não a torção; o TQS calcula a torção do retângulo b × h,
  a·c³·(1/3 − 0,21·c/a·(1 − c⁴/12a⁴)), e a divide pela 7.ª coluna (100 nas vigas, 6 nas lajes): igual ao medido em 6.500 barras. No 5VI as molas do
  arquivo não batem com as medidas (o giro do pilar vem do pórtico); lá só a torção foi conferida.
