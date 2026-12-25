# RPUs do Editor de Lajes Protendidas do TQS: RPU-<nnnn>.DAT, FOR<nnnn>.RPP e RPU2..5

Leitor: `estructo/tqs/rpu_dat.py` (só leitura). Testes: `tests/test_tqs_rpu_dat.py`, com arquivos sintéticos
(nenhuma saída do TQS no repositório). Decifrado em 07/12/2026 (VI.10d2a), a pedido do Eng. Rodrigo, numa obra real
do escritório com 8 plantas protendidas e 127 RPUs vivas (rótulo OBRA-4), conferindo com as listagens texto
`Perdas-<num>.LST` do mesmo pavimento. `<nnnn>` = número da planta de fôrmas; `<num>` = número da RPU.

Hipóteses ainda não conferidas: D-1261.

## Conferências

| conferência | resultado |
|---|---|
| RPUs vivas pelo `.RPP` = RPUs com `Perdas-<num>.LST` | iguais nas 8 plantas |
| x e excentricidade do registro vivo × perfil da listagem de perdas | 127/127, até 0,05 cm |
| lado da ancoragem (offset 240) × 1.º campo da listagem de perdas | 127/127 |
| vetor 33 × P0 da última tabela da listagem | 126/127 a 0,2 % (a outra tem listagem mais antiga que o registro) |
| comprimento do eixo do `.RPP` × comprimento do registro | 124/127 a 0,5 cm (as 3 que diferem têm desvios) |
| largura e direção do `.RPP` × registro | 127/127 |
| tamanho de `RPU2`/`RPU4`/`RPU5` = (8, 4, 10) × Σ pontos das vivas + 1 | 8/8 plantas |
| tamanho de `RPU3` = nº de vivas + 1 | 8/8 plantas |

## RPU-<nnnn>.DAT

Little-endian, int32 e double. O editor ACRESCENTA um registro a cada edição de RPU: o arquivo guarda cópias antigas
e registros de RPUs apagadas (na OBRA-4, 48 registros para 32 RPUs vivas; o vivo nem sempre é o último). Quem diz qual
é o vivo é o `.RPP`. Os primeiros 1028 bytes são cabeçalho do arquivo (em 1008: tamanho do arquivo; não usado).

Registro (cabeçalho de 724 bytes a partir do mágico, posição `p`):

| offset | tipo | campo |
|---|---|---|
| 0 | int | 1234567 (mágico) |
| 4 | int | p − 4 (a posição que o `.RPP` guarda) |
| 8 | int | número da RPU |
| 12 | int | número da laje |
| 28 | int | direção (1 principal, 2 secundária) |
| 32 | 8 double | 4 cantos (x, y) do retângulo da faixa, cm |
| 96, 104, 112 | double | comprimento, largura e altura da laje, cm |
| 120, 128, 136 | double | não decifrados (3,0 ou 2,0; 3,2; 3,2) |
| 144 | int | posição ABSOLUTA do bloco do perfil (em geral p + 724, mas pode estar longe) |
| 148 | int | bytes reservados para o bloco (≥ 43 × 8 × npts; sobra quando a RPU perdeu pontos) |
| 156 | int | npts |
| 164 | double | força total da RPU, tf (P∞ por cordoalha × cordoalhas × cabos) |
| 172 | double | espaçamento? (largura / nº de cabos na maioria) |
| 180 | int | cordoalhas por cabo |
| 188 | int | número de cabos |
| 236 | int | 12345 (sentinela) |
| 240 | int | −1 / +1: o mesmo campo que abre a listagem de perdas (ponta ativa: −1 no fim do perfil, x = L; +1 no início; D-1268) |

Bloco do perfil: 43 vetores × npts doubles, VETOR A VETOR (todos os x, depois todas as excentricidades…), passo npts.

| vetor | conteúdo | estado |
|---|---|---|
| 0 | x ao longo da RPU, cm | conferido |
| 1 | excentricidade do cabo a partir do CG, cm | conferido |
| 33 | P0 (após perdas imediatas), tf da RPU INTEIRA (todos os cabos) | conferido (VI.10d5c, D-1512) |
| 35 | P∞, tf da RPU inteira | conferido pela razão P∞/P0 da listagem e pelo Mcab (D-1512) |
| 36, 37, 40 | altura, largura e CG da seção, cm | hipótese (valores constantes coerentes) |
| 38 | soma das larguras das nervuras no corte, cm (0 = maciça) | conferido pelo Mcab, 127/127 RPUs (D-1512) |
| 39 | espessura da MESA, cm (nervura = altura − mesa) | conferido pelo Mcab, 127/127 RPUs (D-1512) |
| 3/4, 5/6, 7/8, 9/10, 11/12 | (mínimo, máximo) de M/b na faixa da RPU, tf·m/m, nas barras de laje da grelha ELU (b = largura da seção da barra): ato (PP), QP, frequente, rara e HIPERESTÁTICO de protensão | conferido na grelha FOR000nM (VI.10d5c, D-1511): PP mediana 0,006–0,012 tf·m/m; hiper 0,011–0,054 onde a grelha é da mesma rodada |
| 28–32 | média SIMPLES, na faixa (ou na RTE), do momento por metro das barras de laje cortadas, tf·m/m (a barra estreita pesa como a larga; não é o total ÷ largura, D-3011): ato (PP), QP, frequente, rara e hiperestático; na RPU sobre viga protendida, o da viga ÷ largura | conferido na OBRA-7 (25/12/2026) contra as grelhas resolvidas |
| 13, 34 | Mcab por metro com P∞ e com P0, tf·m/m: P·(e + k)/b, k = núcleo do lado OPOSTO ao cabo (e > 0: I/(A·(h − yc)); e ≤ 0: −I/(A·yc)), seção T pela mesa (39) e nervuras (38); sinal oposto ao `mcab_do_cabo` do Estructo | conferido, 8328/8328 valores a 0,2 % (`rpu_dat.mcab_por_metro`, D-1512) |
| 14–19 | (momento usado: média + hiperestático médio ou, pelo critério, o máximo no positivo; D-2668) tensões, kgf/cm², tração +, pares (INFERIOR, superior): 14/15 ato (γp·P0), 16/17 QP, 18/19 frequente (P∞) | conferido na OBRA-4 (soma = −2P/A, mesmo momento externo nas duas fibras; D-1518) |
| 22, 23 | armadura passiva inferior (22) e superior (23), cm²/m; 22 cm²/m é a marca «sem solução»; a mínima dele é máx(0,15 % − 0,5·ρp; 0,05 %)·Ac | conferido na OBRA-7 (25/12/2026) |
| 24, 25 | armadura passiva? | hipótese |
| demais | zeros ou não decifrados | — |

## FOR<nnnn>.RPP (índice do editor)

| parte | formato |
|---|---|
| cabeçalho | double (8,23), int nº de RPUs, double (8,23), int nº de polígonos |
| RTE (× n) | int n, int tipo (2), int marca (1 = apagada, hipótese), n × (x, y) (pode repetir o 1.º ponto no fim), 4 int, double (1,0), 2 int |
| RPU (× nº de RPUs, número = posição a partir de 1) | int direção, int n, n × (x, y) do eixo, double largura, double 0, int ?, int apagada (0/1), int ponteiro (p − 4 do registro vivo, −1 se não há), int m, m × (x, y), nº de RTE × double (fração dos esforços da RTE que a RPU absorve, 1,0 = 100 %), int 0 |
| linhas | int n, n × (int 0, x1, y1, x2, y2), n × int direção |

RTE: conferidas na OBRA-4 (TIPO_01, 4 RTE) pela geometria: cada polígono contém por inteiro o eixo da RPU que grava
1,0 para ele, e nenhuma outra. Na LAZER as 4 RTE têm marca 1 e só RPUs apagadas. O ângulo de projeção não foi achado
(o leitor adota 0). As linhas são as de distribuição desenhadas em planta.

## A grelha de onde saem os momentos

FOR<nnnn>M.GRE, texto. No Modelo VI as seções têm 0,3·Ic (lajes) e 0,4·Ic (vigas) e as molas dos pilares são inteiras (D-3010); no
Modelo IV e no GREELSM.GRE a inércia é inteira. Em RESTRICAO, as molas de giro RX e RY são os campos 4 e 5 (os 1 e 2 são as de
translação). As cargas «ENGAST» são o P·e das RPUs (hiperestático). No Modelo VI o caso do hiperestático do FOR0001.POR fica
vazio: ele entra no pórtico pelos superelementos FOR<nnnn>MSE.GRE.

## RPU2, RPU3, RPU4, RPU5<nnnn>.DAT

Só doubles. O primeiro valor é um cabeçalho (13, 15, 16 e 21,5 na OBRA-4, iguais em todas as plantas). Depois:
`RPU2` 8, `RPU4` 4 e `RPU5` 10 valores por ponto das RPUs vivas; `RPU3` 1 valor por RPU viva (11,0 = CG da seção?).
A ordem interna não foi decifrada (D-1261): o leitor entrega os números crus.
