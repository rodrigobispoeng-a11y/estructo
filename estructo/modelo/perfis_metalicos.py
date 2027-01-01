"""Catálogos comerciais de perfis de aço (N.8, D-2711): U laminado, W, HP e cantoneira de abas iguais da Gerdau; U simples
e U enrijecido (Ue) dobrados da série da NBR 6355. Só geometria e massa, sem cálculo estrutural e sem Qt.

MET.2: soldados CS, CVS e VS da NBR 5884 e tubos quadrados, retangulares e circulares.

Origem (consultada em 24/12/2026):
- W e HP: catálogo Gerdau de perfis estruturais, tabela de bitolas (api.aecweb.com.br, catalogo-gerdau-perfis-estruturais),
  conferido com a tabela de fabricadoprojeto.com.br.
- U laminado: página do Perfil U da Gerdau (mais.gerdau.com.br/produtos/perfil-u-viga-u), conferida com consultatecnica.com.
  O U 3" × 7,44 sai lá com mesa de 35,05 mm, que não fecha com a área publicada; aqui vale 38,05 mm, que fecha.
- Cantoneira: fabricadoprojeto.com.br, conferida com metalica.com.br (a tabela da Gerdau não se deixou ler inteira). A de
  5" × 7/16" ficou fora: a massa e a área publicadas não combinam.
- CS, CVS e VS: séries da NBR 5884, conferidas uma a uma com o catálogo do TQS instalado no escritório; a massa é a das
  três chapas, sem o cordão de solda.
- Tubos: Tabela Técnica de Produtos da Tuper (2021), nas bitolas estruturais e em dez espessuras. Nos quadrados e retangulares
  a tabela traz a massa do tubo redondo de que eles são formados, até 7 % acima da seção acabada.
- U dobrado: catálogo Marcegaglia do Brasil (setembro de 2020) e solucoesmagis.com; Ue: fabricadoprojeto.com.br.

MET.33: `contorno` e `vazio` dão a seção real, com os raios de laminação e de dobra e as mesas inclinadas do U laminado; são o
ponto único de quem desenha ou exporta um perfil. `contorno_vivo` e `retangulos` dão a seção de cantos vivos e mesas de espessura
constante, para as contas que a pedem. A massa é sempre a publicada, nunca a do desenho.

AS.4a: perfis compostos de dois iguais: a dupla cantoneira em T, com a chapa entre as costas (`folga`), e o caixão de dois U ou Ue dobrados,
soldados pelas pontas das mesas. O caixão é um contorno com vazio, como os tubos. A dupla cantoneira são dois corpos: quem desenha ou
exporta usa `contornos`, um por corpo; `contorno` dá a envolvente dela, com a folga preenchida.

MET.37: duas cantoneiras em U ("2LU"), por dentro das mesas do U deitado de um banzo: uma aba de cada uma encosta na mesa e a outra vai para
dentro, na mesma borda. A largura do par é a de dentro do banzo, e por isso ele se resolve pelo nome (`em_u`), fora das tabelas.

BP.1: `catalogo` soma aos de fábrica os perfis próprios do escritório e do projeto (`aco.biblioteca`), que são de uma das famílias de
fábrica e levam a `categoria` do usuário. `oferecidos` são os que as listas e as buscas do mais leve mostram.

BP.2c: o I soldado de mesas diferentes e o T, laminado ou soldado, só existem como perfil próprio (`SO_PROPRIAS`): sem nenhum cadastrado, a
série não aparece (`com_perfis`). A mesa do T fica em cima.

AS.4b: o I soldado de altura variável não tem tabela: o nome traz as medidas (`nome_variavel`) e o catálogo o reconhece sem listá-lo. `h` é a
maior altura e `alturas`, a do início e a do fim da barra; `na_altura` dá a seção num ponto dela.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace
from functools import lru_cache

from estructo.modelo import cabos

U_LAMINADO, U_DOBRADO, UE_DOBRADO = "U laminado Gerdau", "U simples dobrado", "U enrijecido dobrado (Ue)"
W_HP, CANTONEIRA = "W e HP Gerdau", "Cantoneira Gerdau"
SOLDADO = {"CS": "CS soldado", "CVS": "CVS soldado", "VS": "VS soldado"}
TUBO_RETANGULAR, TUBO_CIRCULAR = "Tubo quadrado e retangular", "Tubo circular"
REDONDA = "Barra redonda"                       # maciça, com rosca nas pontas: só tirante (MET.39)
CABO = "Cabo de aço"                            # 6×19 com alma de aço, com laço e grampos nas pontas: só tirante (MET.39c, `modelo.cabos`)
FAMILIAS = (U_DOBRADO, U_LAMINADO, UE_DOBRADO, W_HP, CANTONEIRA)            # as que as listas dos paramétricos oferecem
CHAPAS_DA_DUPLA = (6.3, 8.0, 9.5, 12.5)         # mm: a espessura da chapa de nó entre as duas cantoneiras


def _mm(v: float) -> str:
    return f"{v:g}".replace(".", ",")


DUPLA_CANTONEIRA = {t: f"Dupla cantoneira, chapa de {_mm(t)} mm" for t in CHAPAS_DA_DUPLA}        # uma série por chapa: trocar o perfil não a muda
DUPLO_U = {t: f"Dois U laminados, chapa de {_mm(t)} mm" for t in CHAPAS_DA_DUPLA}
PAR_EM_U = "Duas cantoneiras em U"
CAIXAO_U, CAIXAO_UE = "Caixão de dois U dobrados", "Caixão de dois Ue dobrados"
VARIAVEL = "I soldado de altura variável"
I_MONO, T_LAMINADO, T_SOLDADO = "I soldado de mesas diferentes", "T laminado", "T soldado"
SO_PROPRIAS = (I_MONO, T_LAMINADO, T_SOLDADO)
SOLDADOS = (*SOLDADO.values(), I_MONO, T_SOLDADO, VARIAVEL)                          # de chapas
DOBRADOS = (U_DOBRADO, UE_DOBRADO, CAIXAO_U, CAIXAO_UE)                     # a verificação é da NBR 14762
FAMILIAS_DE_ACO = (*FAMILIAS, *SOLDADO.values(), TUBO_RETANGULAR, TUBO_CIRCULAR, *DUPLA_CANTONEIRA.values(), *DUPLO_U.values(), PAR_EM_U, CAIXAO_U, CAIXAO_UE,
                   VARIAVEL, *SO_PROPRIAS, REDONDA, CABO)
NA_CHAPA_DO_SUPORTE = (U_DOBRADO, UE_DOBRADO, TUBO_RETANGULAR)      # as terças que se parafusam na chapa de pé (MET.9m; o tubo, MET.9x)
FECHADAS = ("TR", "TC", "2U", "2Ue")            # as formas com vazio
DE_COSTAS = ("2L", "2UC")                       # dois perfis soltos, com a chapa entre as costas
DO_PAR = {"2L": ("dupla cantoneira", "das duas cantoneiras"), "2UC": ("um par de U pelas costas", "dos dois U")}        # como as mensagens os chamam
SO_DE_BARRA = {"2L": "a dupla cantoneira só se lança", "2UC": "os dois U pelas costas só se lançam", "2LU": "as duas cantoneiras em U só se lançam",
               "R": "a barra redonda e o cabo de aço só se lançam"}
LARGURA_DO_PAR = 144.0                          # mm, por dentro do U 150 de 3 mm, o banzo padrão da tesoura: a que as listas oferecem

# bitola, massa (kg/m), d, bf, tw, tf (mm), área (cm²)
_W_HP = """\
W 150 13,0 148 100 4,3 4,9 16,6 | W 150 18,0 153 102 5,8 7,1 23,4 | W 150 22,5 152 152 5,8 6,6 29,0 |
W 150 24,0 160 102 6,6 10,3 31,5 | W 150 29,8 157 153 6,6 9,3 38,5 | W 150 37,1 162 154 8,1 11,6 47,8 |
W 200 15,0 200 100 4,3 5,2 19,4 | W 200 19,3 203 102 5,8 6,5 25,1 | W 200 22,5 206 102 6,2 8,0 29,0 |
W 200 26,6 207 133 5,8 8,4 34,2 | W 200 31,3 210 134 6,4 10,2 40,3 | W 200 35,9 201 165 6,2 10,2 45,7 |
W 200 41,7 205 166 7,2 11,8 53,5 | W 200 46,1 203 203 7,2 11,0 58,6 | W 200 52,0 206 204 7,9 12,6 66,9 |
HP 200 53,0 204 207 11,3 11,3 68,1 | W 200 59,0 210 205 9,1 14,2 76,0 | W 200 71,0 216 206 10,2 17,4 91,0 |
W 200 86,0 222 209 13,0 20,6 110,9 | W 250 17,9 251 101 4,8 5,3 23,1 | W 250 22,3 254 102 5,8 6,9 28,9 |
W 250 25,3 257 102 6,1 8,4 32,6 | W 250 28,4 260 102 6,4 10,0 36,6 | W 250 32,7 258 146 6,1 9,1 42,1 |
W 250 38,5 262 147 6,6 11,2 49,6 | W 250 44,8 266 148 7,6 13,0 57,6 | HP 250 62,0 246 256 10,5 10,7 79,6 |
W 250 73,0 253 254 8,6 14,2 92,7 | W 250 80,0 256 255 9,4 15,6 101,9 | HP 250 85,0 254 260 14,4 14,4 108,5 |
W 250 89,0 260 256 10,7 17,3 113,9 | W 250 101,0 264 257 11,9 19,6 128,7 | W 250 115,0 269 259 13,5 22,1 146,1 |
W 310 21,0 303 101 5,1 5,7 27,2 | W 310 23,8 305 101 5,6 6,7 30,7 | W 310 28,3 309 102 6,0 8,9 36,5 |
W 310 32,7 313 102 6,6 10,8 42,1 | W 310 38,7 310 165 5,8 9,7 49,7 | W 310 44,5 313 166 6,6 11,2 57,2 |
W 310 52,0 317 167 7,6 13,2 67,0 | HP 310 79,0 299 306 11,0 11,0 100,0 | HP 310 93,0 303 308 13,1 13,1 119,2 |
W 310 97,0 308 305 9,9 15,4 123,6 | W 310 107,0 311 306 10,9 17,0 136,4 | HP 310 110,0 308 310 15,4 15,5 141,0 |
W 310 117,0 314 307 11,9 18,7 149,9 | HP 310 125,0 312 312 17,4 17,4 159,0 | W 360 32,9 349 127 5,8 8,5 42,1 |
W 360 39,0 353 128 6,5 10,7 50,2 | W 360 44,6 352 171 6,9 9,8 57,7 | W 360 51,0 355 171 7,2 11,6 64,8 |
W 360 58,0 358 172 7,9 13,1 72,5 | W 360 64,0 347 203 7,7 13,5 81,7 | W 360 72,0 350 204 8,6 15,1 91,3 |
W 360 79,0 354 205 9,4 16,8 101,2 | W 360 91,0 353 254 9,5 16,4 115,9 | W 360 101,0 357 255 10,5 18,3 129,5 |
W 360 110,0 360 256 11,4 19,9 140,6 | W 360 122,0 363 257 13,0 21,7 155,3 | W 410 38,8 399 140 6,4 8,8 50,3 |
W 410 46,1 403 140 7,0 11,2 59,2 | W 410 53,0 403 177 7,5 10,9 68,4 | W 410 60,0 407 178 7,7 12,8 76,2 |
W 410 67,0 410 179 8,8 14,4 86,3 | W 410 75,0 413 180 9,7 16,0 95,8 | W 410 85,0 417 181 10,9 18,2 108,6 |
W 460 52,0 450 152 7,6 10,8 66,6 | W 460 60,0 455 153 8,0 13,3 76,2 | W 460 68,0 459 154 9,1 15,4 87,6 |
W 460 74,0 457 190 9,0 14,5 94,9 | W 460 82,0 460 191 9,9 16,0 104,7 | W 460 89,0 463 192 10,5 17,7 114,1 |
W 460 97,0 466 193 11,4 19,0 123,4 | W 460 106,0 469 194 12,6 20,6 135,1 | W 530 66,0 525 165 8,9 11,4 83,6 |
W 530 72,0 524 207 9,0 10,9 91,6 | W 530 74,0 529 166 9,7 13,6 95,1 | W 530 82,0 528 209 9,5 13,3 104,5 |
W 530 85,0 535 166 10,3 16,5 107,7 | W 530 92,0 533 209 10,2 15,6 117,6 | W 530 101,0 537 210 10,9 17,4 130,0 |
W 530 109,0 539 211 11,6 18,8 139,7 | W 610 101,0 603 228 10,5 14,9 130,3 | W 610 113,0 608 228 11,2 17,3 145,3 |
W 610 125,0 612 229 11,9 19,6 160,1 | W 610 140,0 617 230 13,1 22,2 179,3 | W 610 155,0 611 324 12,7 19,0 198,1 |
W 610 174,0 616 325 14,0 21,6 222,8"""
# altura (pol), massa (kg/m), d, bf, tw, tf (mm), área (cm²)
_U_LAMINADO = '''\
3" 6,10 76,2 35,81 4,32 6,93 7,78 | 3" 7,44 76,2 38,05 6,55 6,93 9,48 | 4" 8,04 101,6 40,23 4,67 7,52 10,1 |
4" 9,30 101,6 41,83 6,27 7,52 11,9 | 6" 12,20 152,4 48,77 5,08 8,71 15,5 | 6" 15,62 152,4 51,66 7,98 8,71 19,9 |
8" 17,10 203,2 57,40 5,59 9,50 21,68 | 8" 20,50 203,2 59,51 7,70 9,50 25,93 | 10" 22,77 254 66,04 6,10 11,1 29,0 |
10" 29,76 254 69,57 9,63 11,1 37,9 | 12" 30,80 305 74,0 7,20 12,7 39,3 | 12" 37,00 305 77,0 9,80 12,7 47,4'''
# aba e espessura (pol), aba e espessura (mm), massa (kg/m), área (cm²)
_CANTONEIRA = '''\
1/2" 1/8" 12,7 3,18 0,55 0,70 | 5/8" 1/8" 15,88 3,18 0,71 0,90 | 3/4" 1/8" 19,05 3,18 0,87 1,11 |
7/8" 1/8" 22,2 3,18 1,04 1,32 | 1" 1/8" 25,4 3,18 1,19 1,48 | 1" 3/16" 25,4 4,76 1,73 2,19 |
1" 1/4" 25,4 6,35 2,22 2,84 | 1.1/4" 1/8" 31,75 3,18 1,50 1,93 | 1.1/4" 3/16" 31,75 4,76 2,20 2,77 |
1.1/4" 1/4" 31,75 6,35 2,86 3,62 | 1.1/2" 1/8" 38,1 3,18 1,83 2,32 | 1.1/2" 3/16" 38,1 4,76 2,68 3,42 |
1.1/2" 1/4" 38,1 6,35 3,48 4,45 | 1.3/4" 1/8" 44,45 3,18 2,14 2,71 | 1.3/4" 3/16" 44,45 4,76 3,15 4,00 |
1.3/4" 1/4" 44,45 6,35 4,12 5,22 | 2" 1/8" 50,8 3,18 2,46 3,10 | 2" 3/16" 50,8 4,76 3,63 4,58 |
2" 1/4" 50,8 6,35 4,74 6,06 | 2" 5/16" 50,8 7,94 5,83 7,42 | 2" 3/8" 50,8 9,52 6,99 8,76 |
2.1/2" 3/16" 63,5 4,76 4,57 5,80 | 2.1/2" 1/4" 63,5 6,35 6,10 7,67 | 2.1/2" 5/16" 63,5 7,94 7,44 9,48 |
2.1/2" 3/8" 63,5 9,52 8,78 11,16 | 3" 3/16" 76,2 4,76 5,52 7,03 | 3" 1/4" 76,2 6,35 7,29 9,29 |
3" 5/16" 76,2 7,94 9,07 11,48 | 3" 3/8" 76,2 9,52 10,71 13,61 | 3" 1/2" 76,2 12,7 14,0 17,74 |
3.1/2" 1/4" 88,9 6,35 8,56 10,9 | 3.1/2" 5/16" 88,9 7,94 10,59 13,5 | 3.1/2" 3/8" 88,9 9,52 12,58 16,0 |
4" 1/4" 101,6 6,35 9,81 12,51 | 4" 5/16" 101,6 7,94 12,19 15,48 | 4" 3/8" 101,6 9,52 14,57 18,45 |
4" 7/16" 101,6 11,11 16,80 21,35 | 4" 1/2" 101,6 12,7 19,03 24,19 | 5" 1/4" 127 6,35 12,34 15,73 |
5" 5/16" 127 7,94 15,31 19,5 | 5" 3/8" 127 9,52 18,30 23,29 | 5" 1/2" 127 12,7 24,1 30,64 |
5" 5/8" 127 15,88 29,8 37,8 | 6" 3/8" 152,4 9,52 22,2 28,1 | 6" 1/2" 152,4 12,7 29,2 37,09 |
6" 5/8" 152,4 15,88 36,0 45,86 | 6" 3/4" 152,4 19,05 42,7 54,44 | 8" 5/8" 203,2 15,88 48,7 62,0 |
8" 3/4" 203,2 19,05 57,9 73,81'''
# bw, bf (mm): espessura (mm) e massa (kg/m), aos pares
_U_DOBRADO = """\
50 20: 2,00 1,31 2,25 1,46 2,65 1,69 3,00 1,89 3,35 2,08 3,75 2,29 |
50 25: 2,00 1,47 2,25 1,64 2,65 1,90 3,00 2,12 3,35 2,34 3,75 2,58 |
60 20: 2,00 1,47 2,25 1,64 2,65 1,90 3,00 2,12 3,35 2,34 3,75 2,58 |
68 30: 2,00 1,91 2,25 2,13 2,65 2,48 3,00 2,78 3,35 3,08 3,75 3,41 |
68 40: 2,00 2,22 2,25 2,48 2,65 2,90 3,00 3,25 3,35 3,60 3,75 3,99 |
75 40: 2,00 2,33 2,25 2,61 2,65 3,04 3,00 3,42 3,35 3,79 3,75 4,20 |
80 50: 2,00 2,72 2,25 3,05 2,65 3,56 3,00 4,01 3,35 4,44 3,75 4,94 |
92 30: 2,00 2,28 2,25 2,55 2,65 2,98 3,00 3,35 3,35 3,71 3,75 4,11 |
93 40: 2,00 2,61 2,25 2,92 2,65 3,42 3,00 3,84 3,35 4,26 3,75 4,73 |
100 40: 2,00 2,72 2,25 3,05 2,65 3,56 3,00 4,01 3,35 4,44 3,75 4,94 |
100 50: 2,00 3,04 2,25 3,40 2,65 3,98 3,00 4,48 3,35 4,97 3,75 5,52 4,75 6,88 |
100 60: 2,00 3,35 2,25 3,76 2,65 4,40 3,00 4,95 3,35 5,50 3,75 6,11 |
110 50: 2,00 3,19 2,25 3,58 2,65 4,19 3,00 4,71 3,35 5,23 3,75 5,82 |
120 40: 2,00 3,04 2,25 3,40 2,65 3,98 3,00 4,48 3,35 4,97 3,75 5,52 |
120 50: 2,00 3,35 2,25 3,76 2,65 4,40 3,00 4,95 3,35 5,50 3,75 6,11 |
125 50: 2,00 3,43 2,25 3,84 2,65 4,50 3,00 5,07 3,35 5,63 3,75 6,26 |
127 50: 2,00 3,46 2,25 3,88 2,65 4,54 3,00 5,11 3,35 5,68 3,75 6,32 4,75 7,88 |
150 50: 2,00 3,82 2,25 4,28 2,65 5,02 3,00 5,66 3,35 6,28 3,75 7,00 4,75 8,74 | 150 60: 3,00 6,13 4,75 9,49 |
200 50: 3,00 6,83 4,75 10,60 | 200 75: 3,00 8,01 4,75 12,47"""
# bw, bf, D (mm): espessura (mm) e massa (kg/m), aos pares
_UE_DOBRADO = """\
50 25 10: 1,20 1,06 1,50 1,30 2,00 1,68 2,25 1,86 2,65 2,13 3,00 2,36 |
75 40 15: 1,20 1,67 1,50 2,06 2,00 2,70 2,25 3,01 2,65 3,49 3,00 3,89 |
100 40 17: 1,20 1,94 1,50 2,40 2,00 3,15 2,25 3,52 2,65 4,09 3,00 4,58 3,35 5,05 |
100 50 17: 1,20 2,13 1,50 2,64 2,00 3,47 2,25 3,87 2,65 4,51 3,00 5,05 3,35 5,57 |
125 50 17: 2,00 3,86 2,25 4,31 2,65 5,03 3,00 5,63 3,35 6,23 3,75 6,90 |
150 60 20: 2,00 4,66 2,25 5,21 2,65 6,09 3,00 6,84 3,35 7,57 3,75 8,40 4,25 9,41 4,75 10,39 |
200 75 20: 2,00 5,92 2,25 6,63 | 200 75 25: 2,65 7,96 3,00 8,96 3,35 9,94 3,75 11,05 4,25 12,41 4,75 13,75 |
200 75 30: 6,30 18,23 | 200 100 25: 2,65 9,00 3,00 10,13 3,35 11,25 3,75 12,52 4,25 14,08 4,75 15,61 |
250 85 25: 2,00 7,17 2,25 8,04 2,65 9,41 3,00 10,60 3,35 11,78 3,75 13,11 4,25 14,75 4,75 16,36 6,30 21,20 |
250 100 25: 2,65 10,04 3,00 11,31 3,35 12,57 3,75 13,99 4,25 15,75 4,75 17,48 |
300 85 25: 2,00 7,96 2,25 8,92 2,65 10,45 3,00 11,78 3,35 13,10 3,75 14,58 4,25 16,42 4,75 18,22 6,30 23,67 |
300 100 25: 2,65 11,08 3,00 12,49 3,35 13,88 3,75 15,46 4,25 17,42 4,75 19,34"""
# soldados da NBR 5884, d e bf (mm): grupos separados por vírgula, cada um com tw e depois as espessuras de mesa (mm)
_SOLDADOS = {}
_SOLDADOS["CS"] = """\
150 150: 6.3 8 9.5, 8 9.5 12.5 16 | 200 200: 6.3 9.5, 8 9.5 12.5 16 |
250 250: 6.3 8 9.5, 8 9.5 12.5 16, 9.5 12.5 16 19, 12.5 16 19 22.4 |
300 300: 8 9.5 12.5 16, 9.5 16 19, 12.5 16 19 22.4, 16 19 22.4 25 |
350 350: 8 12.5 16, 9.5 12.5 16 19, 12.5 16 19 22.4, 16 19 22.4 25, 19 25 31.5 |
400 400: 9.5 12.5 16 19, 12.5 16 19 22.4, 16 19 22.4 25, 19 25 31.5 |
450 450: 9.5 16 19 22.4, 12.5 16 19 22.4 25, 16 22.4 25, 19 25 31.5 37.5, 22.4 31.5 37.5 |
500 500: 12.5 16 19 22.4, 16 19 22.4 25, 19 25 31.5, 22.4 31.5 37.5, 25 31.5 37.5 |
550 550: 16 19 22.4 25, 19 22.4 25 31.5 37.5, 22.4 31.5 37.5, 25 31.5 37.5, 31.5 37.5 44.5 |
600 600: 16 19 22.4 25, 19 22.4 25 31.5 37.5, 22.4 25 31.5 37.5, 25 31.5 37.5, 31.5 37.5 44.5 |
650 650: 16 22.4 25 31.5, 19 22.4 25 31.5 37.5, 22.4 25 31.5 37.5, 25 31.5 37.5, 31.5 37.5 44.5"""
_SOLDADOS["CVS"] = """\
150 120: 6.3 8 9.5 | 200 140: 4.8 6.3 8 9.5, 6.3 8 9.5 12.5, 8 12.5 16 |
250 170: 4.8 8, 6.3 8, 8 9.5 12.5 16, 12.5 16 19 | 300 200: 8 9.5 12.5 16, 9.5 16 19, 12.5 19 22.4 |
300 250: 8 9.5 12.5 16, 9.5 16 19, 12.5 19 22.4 | 350 250: 9.5 12.5 16 19, 12.5 19 22.4 25, 16 25 |
400 300: 8 12.5, 9.5 12.5 16 19, 12.5 19 22.4 25, 16 25 |
450 300: 12.5 16 19, 16 19 22.4 25, 19 25 31.5, 22.4 25 31.5 |
500 350: 9.5 16, 12.5 16 19, 16 19 22.4 25, 19 25 31.5, 22.4 25 31.5 37.5 44.5, 25 31.5 |
550 400: 16 19 22.4 25, 19 25 31.5, 22.4 25 31.5 37.5 44.5, 25 31.5 37.5 44.5 |
600 400: 12.5 16, 16 19 22.4 25, 19 25 31.5, 22.4 31.5 37.5 44.5, 25 37.5 |
650 450: 16 19 22.4 25, 19 25 31.5 37.5, 22.4 25 31.5 37.5 44.5, 25 50 | 700 500: 12.5 19, 16 19 25 31.5, 19 25 31.5 |
750 500: 16 25 31.5, 19 25 31.5 | 800 550: 16 22.4 25 31.5, 19 25 31.5 | 850 600: 16 25 31.5, 19 25 31.5 |
900 600: 16 25 31.5, 19 25 31.5 | 950 650: 16 25 31.5, 19 25 31.5 | 1000 700: 16 25 31.5, 19 25 31.5"""
_SOLDADOS["VS"] = """\
150 100: 4.8 6.3 8 9.5, 6.3 8 9.5 | 200 120: 4.8 6.3 8 9.5 | 200 130: 4.8 6.3 8 9.5 | 250 120: 4.8 6.3 8 9.5 |
250 140: 4.8 6.3 8 9.5 | 250 160: 4.8 6.3 8 9.5 | 300 120: 4.8 6.3 8 9.5 | 300 140: 4.8 6.3 8 9.5 |
300 160: 4.8 6.3 8 9.5 | 300 180: 4.8 8 9.5 12.5 | 350 140: 4.8 6.3 8 9.5 | 350 160: 4.8 6.3 8 9.5 |
350 180: 4.8 6.3 8 9.5 | 350 200: 4.8 8 9.5 12.5 | 400 140: 4.8 6.3 8 9.5 | 400 160: 4.8 6.3 8 9.5 |
400 180: 4.8 6.3 8 9.5 | 400 200: 4.8 8 9.5 12.5 | 450 200: 6.3 9.5 12.5 16 19 | 450 250: 6.3 9.5 12.5 16 19 |
500 250: 6.3 9.5 12.5 16 19 | 550 250: 6.3 9.5 12.5 16 19 | 600 300: 8 9.5 12.5 16 19 22.4 25 |
650 300: 8 9.5 12.5 16 19 22.4 25 | 700 320: 8 12.5 16 19 22.4 25 | 750 320: 8 12.5 16 19 22.4 25 |
800 320: 8 12.5 16 19 22.4 25 | 850 350: 8 12.5 16 19 22.4 25 | 900 350: 8 12.5 16 19 22.4 25 |
950 350: 8 12.5 16 19 22.4 25 | 1000 400: 8 12.5 16 19 22.4 25 | 1100 400: 9.5 12.5 16 19 22.4 25 |
1200 450: 9.5 16 19 22.4 25 31.5 | 1300 450: 12.5 16 19 22.4 25 31.5 | 1400 500: 12.5 16 19 22.4 25 31.5 37.5 44.5 |
1500 500: 12.5 16 19 22.4 25 31.5 37.5 44.5 | 1600 500: 12.5 22.4 25 31.5 37.5 44.5 |
1700 500: 12.5 22.4 25 31.5 37.5 44.5 | 1800 500: 12.5 22.4 25 31.5 37.5 44.5, 16 31.5 37.5 44.5 |
1900 500: 16 25 31.5 37.5 44.5 | 2000 550: 16 25 31.5 37.5 44.5"""
# tubos quadrados e retangulares, bf e d (mm): espessura (mm) e massa do tubo de origem (kg/m), aos pares
_TUBO_RETANGULAR = """\
50 50: 2 2.99 2.65 3.89 3 4.37 3.75 5.35 4.75 6.60 6.3 8.38 |
60 60: 2 3.62 2.65 4.72 3 5.31 3.75 6.53 4.75 8.09 6.3 10.36 |
70 70: 2 4.24 2.65 5.56 3 6.25 3.75 7.71 4.75 9.58 6.3 12.33 |
80 80: 2 4.87 2.65 6.39 3 7.19 3.75 8.88 4.75 11.07 6.3 14.31 |
90 90: 2 5.50 2.65 7.22 3 8.13 3.75 10.06 4.75 12.56 6.3 16.29 |
100 100: 2 6.13 2.65 8.05 3 9.08 3.75 11.24 4.75 14.05 6.3 18.27 8 23.48 |
120 120: 3.75 13.75 4.75 17.29 6.3 22.70 8 28.49 9.5 33.48 |
150 150: 3.75 17.27 4.75 21.76 6.3 28.62 8 36.00 9.5 42.40 12.5 51.57 16 64.63 |
180 180: 4.75 26.22 6.3 34.54 8 43.52 9.5 51.33 12.5 63.68 16 80.14 |
200 200: 4.75 29.20 6.3 38.48 8 48.53 9.5 57.28 12.5 74.44 16 93.91 |
220 220: 4.75 32.17 6.3 42.43 8 53.54 9.5 63.23 12.5 79.68 16 100.61 |
250 250: 6.3 47.96 8 60.56 9.5 71.57 12.5 93.25 16 117.97 | 40 60: 2 2.99 2.65 3.89 3 4.37 3.75 5.35 4.75 6.60 |
40 80: 2 3.62 2.65 4.72 3 5.31 3.75 6.53 4.75 8.09 | 50 80: 2 3.93 2.65 5.14 3 5.78 3.75 7.12 4.75 8.83 6.3 11.34 |
50 100: 2 4.56 2.65 5.97 3 6.72 3.75 8.29 4.75 10.33 6.3 13.32 |
60 120: 2 5.50 2.65 7.22 3 8.13 3.75 10.06 4.75 12.56 6.3 16.29 |
80 120: 2 6.13 2.65 8.05 3 9.08 3.75 11.24 4.75 14.05 6.3 18.27 |
50 150: 2 6.13 2.65 8.05 3 9.08 3.75 11.24 4.75 14.05 6.3 18.27 |
100 150: 3.75 14.33 4.75 18.04 6.3 23.68 8 29.74 9.5 34.96 |
80 160: 3.75 13.75 4.75 17.29 6.3 22.70 8 28.49 9.5 33.48 |
100 200: 3.75 17.27 4.75 21.76 6.3 28.62 8 36.00 9.5 42.40 12.5 51.57 16 64.63 |
150 200: 3.75 19.91 4.75 25.11 6.3 33.06 8 41.65 9.5 49.10 |
100 250: 3.75 19.91 4.75 25.11 6.3 33.06 8 41.65 9.5 49.10 12.5 59.34 16 74.57 |
150 250: 4.75 29.20 6.3 38.48 8 48.53 9.5 57.28 12.5 74.44 16 93.91 |
200 250: 6.3 42.43 8 53.54 9.5 63.23 12.5 80.30 16 101.40 |
100 300: 4.75 29.20 6.3 38.48 8 48.53 9.5 57.28 12.5 73.83 16 93.12 |
150 300: 6.3 42.43 8 53.54 9.5 63.23 12.5 80.30 16 101.40 | 200 300: 6.3 47.96 8 60.56 9.5 71.57"""
# tubos circulares, diâmetro (mm): espessura (mm) e massa (kg/m), aos pares
_TUBO_CIRCULAR = """\
33.70: 2 1.56 2.65 2.03 3 2.27 3.75 2.77 4.75 3.39 | 42.20: 2 1.98 2.65 2.58 3 2.90 3.75 3.56 4.75 4.39 |
48.30: 2 2.28 2.65 2.98 3 3.35 3.75 4.12 4.75 5.10 | 60.30: 2 2.88 2.65 3.77 3 4.24 3.75 5.23 4.75 6.51 6.3 8.39 |
73.00: 2 3.50 2.65 4.60 3 5.18 3.75 6.40 4.75 8.00 6.3 10.36 |
76.20: 2 3.66 2.65 4.81 3 5.42 3.75 6.70 4.75 8.37 6.3 10.86 |
88.90: 2 4.29 2.65 5.64 3 6.36 3.75 7.87 4.75 9.86 6.3 12.83 |
101.60: 2 4.91 2.65 6.47 3 7.29 3.75 9.05 4.75 11.35 6.3 14.81 |
114.30: 2 5.54 2.65 7.30 3 8.23 3.75 10.22 4.75 12.83 6.3 16.78 |
127.00: 2 6.17 2.65 8.13 3 9.17 3.75 11.40 4.75 14.32 6.3 18.75 8 23.48 9.5 27.53 |
141.30: 3.75 12.72 4.75 15.99 6.3 20.97 8 26.30 9.5 30.88 |
168.30: 3.75 15.22 4.75 19.16 6.3 25.17 8 31.62 9.5 37.20 12.5 48.03 16 60.09 |
219.10: 3.75 19.91 4.75 25.11 6.3 33.06 8 41.65 9.5 49.10 12.5 63.68 16 80.14 |
273.00: 4.75 31.42 6.3 41.43 8 52.28 9.5 61.73 12.5 80.30 16 101.40 |
323.80: 6.3 49.33 8 62.30 9.5 73.63 12.5 95.96 16 121.45"""
# barras redondas laminadas: diâmetro (mm) e em polegadas; a área é a do círculo
DIAMETROS_REDONDOS = {9.5: '3/8"', 12.7: '1/2"', 15.9: '5/8"', 19.05: '3/4"', 22.2: '7/8"', 25.4: '1"', 31.8: '1 1/4"', 38.1: '1 1/2"'}


@dataclass(frozen=True)
class Perfil:
    """Medidas em mm e massa em kg/m. `forma`: "I", "U", "Ue", "T", "L" (na cantoneira h = b = aba),
    "TR" (tubo quadrado ou retangular), "TC" (circular, h = b = diâmetro) ou "R" (barra redonda maciça, todas as medidas = diâmetro); nos compostos, "2L", "2UC" (dois U pelas costas), "2LU" (duas cantoneiras em U), "2U" e "2Ue", com `b` do conjunto.
    `area` em cm², a publicada (0 = a fonte só traz a massa). `folga`: nos de `DE_COSTAS`, entre as costas dos dois; no "2LU", entre as pontas das abas. `categoria`: a que o
    usuário deu ao perfil próprio; vazia nos de fábrica. `raio`: do U laminado e da cantoneira próprios, entre as abas (0 = pela regra). `mesa`: a do U laminado próprio (`MESA_…`).
    `mesas`: no I de mesas diferentes, (largura, espessura) da de cima e da de baixo; `b` e `tf` são os maiores das duas."""
    nome: str
    familia: str
    forma: str
    h: float
    b: float
    tw: float
    tf: float
    massa: float
    enrijecedor: float = 0.0
    area: float = 0.0
    folga: float = 0.0
    categoria: str = ""
    raio: float = 0.0
    mesa: str = ""
    mesas: tuple[tuple[float, float], ...] = ()
    alturas: tuple[float, float] | tuple[()] = ()       # mm, no início e no fim da barra; só na altura variável


def _n(texto: str) -> float:
    return float(texto.replace(",", "."))


def _linhas(tabela: str) -> list[str]:
    return [t.strip() for t in tabela.split("|")]


def _v(valor: str) -> str:
    """Duas casas com vírgula, como nos outros nomes do catálogo."""
    return f"{_n(valor):.2f}".replace(".", ",")


# a designação arredonda a massa; nestes ela não é o arredondamento da massa das três chapas (d, bf, tw, tf: designação)
_DESIGNACAO = {(500, 500, 12.5, 19): 195, (200, 140, 4.8, 8): 24, (250, 160, 4.8, 9.5): 32, (350, 140, 4.8, 6.3): 26,
               (350, 160, 4.8, 6.3): 28, (350, 180, 4.8, 6.3): 30, (400, 160, 4.8, 8): 34, (400, 200, 4.8, 8): 39,
               (650, 300, 8, 22.4): 143}


def _soldados() -> list[Perfil]:
    lista = []
    for serie, tabela in _SOLDADOS.items():
        achados = []
        for linha in _linhas(tabela):
            medidas, grupos = linha.split(": ")
            d, b = map(float, medidas.split())
            for grupo in grupos.split(", "):
                tw, *mesas = map(float, grupo.split())
                for tf in mesas:
                    massa = 0.00785 * (2 * b * tf + (d - 2 * tf) * tw)
                    achados.append((f"{serie} {d:g} × {_DESIGNACAO.get((d, b, tw, tf), round(massa))}", d, b, tw, tf, massa))
        nomes = [a[0] for a in achados]
        # a série VS repete a designação com larguras diferentes (VS 300 × 28 tem bf 120 e 140)
        lista += [Perfil(n if nomes.count(n) == 1 else f"{n} (bf {b:g})", SOLDADO[serie], "I", d, b, tw, tf, round(massa, 1))
                  for n, d, b, tw, tf, massa in achados]
    return lista


# --- altura variável (AS.4b) ---------------------------------------------------------------------------------------------
_NUMERO = r"(\d+(?:,\d+)?)"
_VARIAVEL = re.compile(rf"IV {_NUMERO}/{_NUMERO} × {_NUMERO} × {_NUMERO} × {_NUMERO}")
MEDIDAS_VARIAVEL = {"altura no início": (100.0, 3000.0), "altura no fim": (100.0, 3000.0), "largura da mesa": (50.0, 1000.0),
                    "espessura da alma": (3.0, 100.0), "espessura da mesa": (3.0, 100.0)}


def nome_variavel(inicio: float, fim: float, mesa: float, tw: float, tf: float) -> str:
    """O nome do I soldado (mm) que vai da altura `inicio` à altura `fim`; ValueError quando as medidas não fazem um perfil."""
    medidas = tuple(round(float(v), 2) for v in (inicio, fim, mesa, tw, tf))
    for v, (campo, (de, ate)) in zip(medidas, MEDIDAS_VARIAVEL.items()):
        if not de <= v <= ate:
            raise ValueError(f"{campo} fora de {_mm(de)} a {_mm(ate)} mm")
    if medidas[0] == medidas[1]:
        raise ValueError("as duas alturas são iguais: use um perfil soldado do catálogo")
    if min(medidas[:2]) <= 3 * medidas[4]:
        raise ValueError("a menor altura não deixa alma entre as mesas")
    if medidas[2] <= 3 * medidas[3]:
        raise ValueError("a mesa é estreita demais para a alma")
    a, b, c, d, e = map(_mm, medidas)
    return f"IV {a}/{b} × {c} × {d} × {e}"


@lru_cache(maxsize=4096)
def _variavel(nome: str) -> Perfil | None:
    achado = _VARIAVEL.fullmatch(nome) if isinstance(nome, str) else None
    if achado is None:
        return None
    h0, h1, b, tw, tf = map(_n, achado.groups())
    try:
        if nome_variavel(h0, h1, b, tw, tf) != nome:
            return None
    except ValueError:
        return None
    return Perfil(nome, VARIAVEL, "I", max(h0, h1), b, tw, tf, 0.00785 * (2 * b * tf + ((h0 + h1) / 2 - 2 * tf) * tw), alturas=(h0, h1))


def na_altura(p: Perfil, t: float) -> Perfil:
    """A seção na fração `t` da barra, de 0 no início a 1 no fim; o próprio perfil quando a altura não varia."""
    if not p.alturas:
        return p
    h = p.alturas[0] + (p.alturas[1] - p.alturas[0]) * t
    return replace(p, h=h, massa=0.00785 * (2 * p.b * p.tf + (h - 2 * p.tf) * p.tw), alturas=())


def invertido(nome: str) -> str:
    """O nome do perfil da mesma barra lançada ao contrário."""
    p = _variavel(nome)
    return nome if p is None else nome_variavel(*reversed(p.alturas), p.b, p.tw, p.tf)


def medidas_do_variavel(nome: str) -> tuple[float, ...]:
    """As cinco medidas, em mm e na ordem de `nome_variavel`; vazio nos perfis de tabela."""
    p = _variavel(nome)
    return () if p is None else (*p.alturas, p.b, p.tw, p.tf)


def mesmas_alturas(p: Perfil) -> list[Perfil]:
    """Os de altura variável com as alturas e a mesa de `p`, nas chapas comerciais: entre eles se escolhe o mais leve."""
    saida = [p]
    for tw in (4.75, 6.3, 8.0, 9.5, 12.5):
        for tf in (6.3, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0):
            try:
                nome = nome_variavel(*p.alturas, p.b, tw, tf)
            except ValueError:
                continue
            if tw <= tf and nome != p.nome:
                saida.append(_variavel(nome))
    return saida


_DO_PAR_EM_U = re.compile(r"2(L .+) em U \((\d+(?:,\d+)?) mm\)")


class _Catalogo(dict):
    """Os perfis de tabela, que são os que se listam. Pelo nome também se acham os de altura variável e o par de cantoneiras em U de outra largura."""

    def __init__(self, perfis) -> None:
        super().__init__(perfis)
        self.pares: dict[str, Perfil] = {}

    def _pelo_nome(self, nome) -> Perfil | None:
        return _variavel(nome) or self._par(nome)

    def _par(self, nome) -> Perfil | None:
        if nome in self.pares:
            return self.pares[nome]
        m = _DO_PAR_EM_U.fullmatch(nome) if isinstance(nome, str) else None
        um = dict.get(self, m[1]) if m else None
        if um is None or um.familia != CANTONEIRA:
            return None
        largura = _n(m[2])
        p = _par_em_u(um, largura)
        if p.folga < 0 or p.nome != nome:
            return None
        self.pares[nome] = p
        return p

    def __missing__(self, nome) -> Perfil:
        p = self._pelo_nome(nome)
        if p is None:
            raise KeyError(nome)
        return p

    def __contains__(self, nome) -> bool:
        return super().__contains__(nome) or self._pelo_nome(nome) is not None

    def get(self, nome, padrao=None):
        return super().get(nome) or self._pelo_nome(nome) or padrao


def _par_em_u(um: Perfil, largura: float) -> Perfil:
    return replace(um, nome=f"2{um.nome} em U ({_mm(largura)} mm)", familia=PAR_EM_U, forma="2LU", b=largura, massa=2 * um.massa, area=2 * um.area, folga=largura - 2 * um.b)


def em_u(cantoneira: str, largura: float) -> str:
    """O nome do par de cantoneiras em U com `largura` (mm) de fora a fora; vazio quando as duas não cabem."""
    um = perfil(cantoneira)
    p = _par_em_u(um, round(largura, 1)) if um.familia == CANTONEIRA else None
    return p.nome if p is not None and p.folga >= 0 else ""


def separado(nome: str) -> tuple[str, int]:
    """(perfil, quantas peças): as duas cantoneiras em U se compram, se cortam e se listam uma a uma. O perfil da peça do IFC pode não estar no
    catálogo."""
    p = catalogo().get(nome)
    return (componente(p).nome, 2) if p is not None and p.forma == "2LU" else (nome, 1)


def escrito(nome: str) -> str:
    """O perfil como vai junto da barra no desenho: «2 L 2" × 1/4"» nas duas cantoneiras em U."""
    um, quantos = separado(nome)
    return f"{quantos} {um}" if quantos > 1 else nome


def pares_da_largura(largura: float) -> list[Perfil]:
    """Os pares de cantoneiras em U com `largura` (mm) de fora a fora."""
    return [perfil(n) for p in list(catalogo().values()) if p.familia == CANTONEIRA and (n := em_u(p.nome, largura))]


def largura_interna(p: Perfil) -> float:
    """mm entre as mesas do U, onde a mesa se junta com a alma; zero nas outras formas."""
    if p.forma != "U":
        return 0.0
    cai = inclinacao_da_mesa(p) * (p.b - p.tw) / 2 if p.familia == U_LAMINADO else 0.0
    return p.h - 2 * (p.tf + cai)


def fundo_livre(p: Perfil) -> float:
    """m, da face de fora da alma do U até onde acaba o raio entre ela e a mesa: a barra por dentro das mesas vai até aí."""
    return raios(p)[1] if p.familia in DOBRADOS else p.tw / 1000 + raios(p)[0]


@lru_cache(maxsize=1)
def de_fabrica() -> dict[str, Perfil]:
    """Os perfis das tabelas pelo nome, na ordem de `FAMILIAS` e das tabelas."""
    lista = []
    for linha in _linhas(_U_DOBRADO):
        medidas, pares = linha.split(": ")
        h, b = medidas.split()
        pares = pares.split()
        lista += [Perfil(f"U {h} × {b} × {t}", U_DOBRADO, "U", _n(h), _n(b), _n(t), _n(t), _n(m))
                  for t, m in zip(pares[::2], pares[1::2])]
    for linha in _linhas(_U_LAMINADO):
        pol, massa, h, b, tw, tf, area = linha.split()
        lista.append(Perfil(f"U {pol} × {massa}", U_LAMINADO, "U", _n(h), _n(b), _n(tw), _n(tf), _n(massa), area=_n(area)))
    for linha in _linhas(_UE_DOBRADO):
        medidas, pares = linha.split(": ")
        h, b, d = medidas.split()
        pares = pares.split()
        lista += [Perfil(f"Ue {h} × {b} × {d} × {t}", UE_DOBRADO, "Ue", _n(h), _n(b), _n(t), _n(t), _n(m), _n(d))
                  for t, m in zip(pares[::2], pares[1::2])]
    for linha in _linhas(_W_HP):
        serie, bitola, massa, h, b, tw, tf, area = linha.split()
        lista.append(Perfil(f"{serie} {bitola} × {massa}", W_HP, "I", _n(h), _n(b), _n(tw), _n(tf), _n(massa), area=_n(area)))
    for linha in _linhas(_CANTONEIRA):
        aba, esp, b, t, massa, area = linha.split()
        lista.append(Perfil(f"L {aba} × {esp}", CANTONEIRA, "L", _n(b), _n(b), _n(t), _n(t), _n(massa), area=_n(area)))
    lista += _soldados()
    for linha in _linhas(_TUBO_RETANGULAR):
        medidas, pares = linha.split(": ")
        b, h = map(_n, medidas.split())
        pares = pares.split()
        nome = f"TQ {h:g}" if h == b else f"TR {h:g} × {b:g}"
        lista += [Perfil(f"{nome} × {_v(t)}", TUBO_RETANGULAR, "TR", h, b, _n(t), _n(t), _n(m))
                  for t, m in zip(pares[::2], pares[1::2])]
    for linha in _linhas(_TUBO_CIRCULAR):
        d, pares = linha.split(": ")
        pares = pares.split()
        lista += [Perfil(f"TC {_v(d)} × {_v(t)}", TUBO_CIRCULAR, "TC", _n(d), _n(d), _n(t), _n(t), _n(m))
                  for t, m in zip(pares[::2], pares[1::2])]
    redondas = [Perfil(f"Ø {n}", REDONDA, "R", d, d, d, d, round(0.00785 * math.pi * d ** 2 / 4, 2), area=math.pi * d ** 2 / 400) for d, n in DIAMETROS_REDONDOS.items()]
    dos_cabos = [Perfil(f"Cabo {cabos.medida(d)} mm", CABO, "R", d, d, d, d, round(cabos.massa(d), 3), area=cabos.area(d) / 100) for d in cabos.DIAMETROS]
    return {p.nome: p for p in (*lista, *compostos(lista), *redondas, *dos_cabos)}


def flexivel(nome: str) -> bool:
    """A barra que não resiste a compressão nem a flexão: só trabalha esticada."""
    p = catalogo().get(nome)
    return p is not None and p.familia in (REDONDA, CABO)


def do_cabo(nome: str) -> float:
    """MET.39c: o diâmetro (mm) do cabo de aço; 0 nos outros perfis."""
    p = catalogo().get(nome)
    return p.h if p is not None and p.familia == CABO else 0.0


def o_flexivel(nome: str) -> str:
    """Como as mensagens chamam o tirante deste perfil."""
    return "o cabo de aço" if do_cabo(nome) else "a barra redonda"


def so_esticado(nome: str) -> str:
    return f"{o_flexivel(nome)} só trabalha {'esticado' if do_cabo(nome) else 'esticada'}"


def compostos(lista) -> list[Perfil]:
    """AS.4a: as duplas cantoneiras, os dois U pelas costas e os caixões dos perfis da lista."""
    duplas = [replace(p, nome=f"2{p.nome} ({_mm(t)} mm)", familia=familia, forma=forma, b=2 * p.b + t, massa=2 * p.massa, area=2 * p.area, folga=t)
              for um, forma, series in ((CANTONEIRA, "2L", DUPLA_CANTONEIRA), (U_LAMINADO, "2UC", DUPLO_U)) for t, familia in series.items()
              for p in lista if p.familia == um]
    caixoes = [replace(p, nome=f"2{p.nome}", familia=familia, forma=f"2{p.forma}", b=2 * p.b, massa=2 * p.massa)
               for um, familia in ((U_DOBRADO, CAIXAO_U), (UE_DOBRADO, CAIXAO_UE)) for p in lista if p.familia == um]
    return [*duplas, *caixoes, *(q for p in lista if p.familia == CANTONEIRA for q in (_par_em_u(p, LARGURA_DO_PAR),) if q.folga >= 0)]


# --- perfis próprios (BP.1) ---------------------------------------------------------------------------------------------
# Quem os lê, confere e guarda é `estructo.aco.biblioteca`; aqui fica só o catálogo somado, porque é daqui que todos o leem.
_ATUAL: dict[str, Perfil] | None = None
_FORA_DE_USO: frozenset[str] = frozenset()
_AO_MUDAR: list = []


def ao_mudar(limpar) -> None:
    """`limpar()` roda quando os perfis próprios mudam: para as memórias que guardam conta pelo nome do perfil."""
    _AO_MUDAR.append(limpar)


def catalogo() -> dict[str, Perfil]:
    """Todos os perfis pelo nome: os de fábrica e depois os próprios."""
    if _ATUAL is None:
        definir_proprios(())
        from estructo.aco import biblioteca
        biblioteca.herdar()                         # no processo de trabalho, os do programa que o abriu
    return _ATUAL


def definir_proprios(proprios, fora_de_uso=()) -> None:
    """Troca os perfis próprios do catálogo e os nomes que as listas deixam de oferecer. Só `aco.biblioteca` chama."""
    global _ATUAL, _FORA_DE_USO
    proprios = list(proprios)
    antes, fabrica = _ATUAL, de_fabrica()
    _ATUAL = _Catalogo(fabrica | {p.nome: p for p in (*compostos(proprios), *proprios) if p.nome not in fabrica})
    _FORA_DE_USO = frozenset(fora_de_uso)
    if antes is not None:
        opcoes.cache_clear()
        for limpar in _AO_MUDAR:
            limpar()


def fora_de_uso(p: Perfil) -> bool:
    """O composto acompanha o perfil de que é feito."""
    return bool(_FORA_DE_USO) and nome_do_componente(p) in _FORA_DE_USO


def oferecidos(familias, *atuais: str) -> list[Perfil]:
    """Os perfis das famílias que as listas e as buscas mostram: sem os que o escritório tirou de uso, mas sempre com os `atuais`, os das peças.
    Família inteira fora de uso: todos, para a lista não ficar vazia."""
    todos = [p for p in catalogo().values() if p.familia in familias]
    return [p for p in todos if p.nome in atuais or not fora_de_uso(p)] or todos


def com_perfis(familias, *atuais: str) -> tuple[str, ...]:
    """As famílias que têm perfil no catálogo, e as dos `atuais`: as séries só do escritório somem enquanto ele não cadastra nenhum."""
    tem = {p.familia for p in catalogo().values() if p.familia in SO_PROPRIAS}
    return tuple(f for f in familias if f not in SO_PROPRIAS or f in tem or f in atuais)


def mesas_do_i(p: Perfil) -> tuple[tuple[float, float], tuple[float, float]]:
    """(mm) (largura, espessura) da mesa de cima e da de baixo do I; no T, a de baixo é a própria alma, sem espessura."""
    if p.forma == "T":
        return (p.b, p.tf), (p.tw, 0.0)
    return p.mesas or ((p.b, p.tf),) * 2


def mesa_do_lado(p: Perfil, v: float) -> tuple[float, float]:
    """(mm) (largura, espessura) da mesa de cima, com `v` positivo, ou da de baixo."""
    return mesas_do_i(p)[0 if v > 0 else 1]


def nome_do_componente(p: Perfil) -> str:
    if not p.forma.startswith("2"):
        return p.nome
    if p.forma == "2LU":
        return p.nome[1:].partition(" em U")[0]
    return p.nome[1:].rpartition(" (")[0] if p.folga else p.nome[1:]


def componente(p: Perfil) -> Perfil:
    """Um dos dois perfis do composto, como está no catálogo; o próprio perfil quando não é composto."""
    return catalogo()[nome_do_componente(p)] if p.forma.startswith("2") else p


def perfil(nome: str) -> Perfil:
    p = catalogo().get(nome)
    if p is None:
        raise ValueError(f"perfil fora do catálogo: {nome or 'vazio'}")
    return p


# listas que um parâmetro pode oferecer (`Parametro.lista`)
QUADRADO, REAIS = "Perfil quadrado", "Perfis reais"
_FAMILIAS_DA_LISTA = {"perfis": FAMILIAS, "perfis dos banzos": (U_DOBRADO, U_LAMINADO, UE_DOBRADO, W_HP, T_LAMINADO, T_SOLDADO),
                      "perfis da alma": (CANTONEIRA, U_DOBRADO, U_LAMINADO, UE_DOBRADO)}
LISTAS = ("geometria da treliça", *_FAMILIAS_DA_LISTA)


@lru_cache(maxsize=None)
def opcoes(lista: str) -> tuple[str, ...]:
    if lista == "geometria da treliça":
        return (QUADRADO, REAIS)
    if lista not in _FAMILIAS_DA_LISTA:
        raise ValueError(f"lista desconhecida: {lista} (use {', '.join(LISTAS)})")
    return tuple(p.nome for f in _FAMILIAS_DA_LISTA[lista] for p in catalogo().values() if p.familia == f)


def retangulos(p: Perfil) -> list[tuple[float, float, float, float]]:
    """As chapas da seção em m, (x0, x1, y0, y1), sobrepostas nos cantos. Alma vertical, centro da caixa na origem; o U abre
    para +x e a cantoneira tem o canto embaixo, à esquerda."""
    x, y, tw, tf, d = p.b / 2000, p.h / 2000, p.tw / 1000, p.tf / 1000, p.enrijecedor / 1000
    if p.forma in ("TC", "R"):
        raise ValueError("a seção circular não é soma de retângulos: use `contorno` e `vazio`")
    if p.forma == "2LU":
        um = [(x0 - x + p.h / 2000, x1 - x + p.h / 2000, y0, y1) for x0, x1, y0, y1 in retangulos(componente(p))]
        return [*um, *((-x1, -x0, y0, y1) for x0, x1, y0, y1 in um)]
    if p.forma.startswith("2"):
        um = componente(p)
        meio = (p.b - um.b) / 2000                           # do centro do conjunto ao de cada perfil
        lados = [(x0 + meio, x1 + meio, -y1, -y0) for x0, x1, y0, y1 in retangulos(um)] if p.forma in DE_COSTAS else \
            [(-x1 + meio, -x0 + meio, y0, y1) for x0, x1, y0, y1 in retangulos(um)]
        return [*((-x1, -x0, y0, y1) for x0, x1, y0, y1 in lados), *lados]
    if p.forma == "L":
        return [(-x, -x + tw, -y, y), (-x, x, -y, -y + tf)]
    if p.forma in ("I", "T"):
        (bs, ts), (bi, ti) = mesas_do_i(p)
        r = [(-tw / 2, tw / 2, -y, y), (-bi / 2000, bi / 2000, -y, -y + ti / 1000), (-bs / 2000, bs / 2000, y - ts / 1000, y)]
        return r if ti else [r[0], r[2]]
    alma = (-x, -x + tw, -y, y)
    r = [alma, (-x, x, -y, -y + tf), (-x, x, y - tf, y)]
    if p.forma == "TR":
        return r + [(x - tw, x, -y, y)]
    return r + ([(x - tw, x, -y, -y + d), (x - tw, x, y - d, y)] if p.forma == "Ue" else [])


def contorno_vivo(p: Perfil) -> list[tuple[float, float]]:
    """O contorno (m) sem raios e com as mesas de espessura constante, na posição de `retangulos`. Desenho e exportação usam `contorno`."""
    x, y, tw, tf, d = p.b / 2000, p.h / 2000, p.tw / 1000, p.tf / 1000, p.enrijecedor / 1000
    if p.forma == "L":
        return [(-x, -y), (x, -y), (x, -y + tf), (-x + tw, -y + tf), (-x + tw, y), (-x, y)]
    if p.forma in ("TC", "R"):
        return _circulo(x)
    if p.forma == "2L":
        a = p.folga / 2000 + tw
        return [(-a, -y), (a, -y), (a, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf), (-a, y - tf)]
    if p.forma == "2LU":
        i = x - tw
        return [(-x, -y), (x, -y), (x, y), (i, y), (i, -y + tf), (-i, -y + tf), (-i, y), (-x, y)]
    if p.forma in ("TR", "2U", "2Ue"):
        return [(-x, -y), (x, -y), (x, y), (-x, y)]
    if p.forma == "2UC":
        a = p.folga / 2000 + tw
        return [(-x, -y), (x, -y), (x, -y + tf), (a, -y + tf), (a, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf),
                (-a, y - tf), (-a, -y + tf), (-x, -y + tf)]
    if p.forma == "I":
        a, ((bs, ts), (bi, ti)) = tw / 2, mesas_do_i(p)
        s, i, ts, ti = bs / 2000, bi / 2000, ts / 1000, ti / 1000
        return [(-i, -y), (i, -y), (i, -y + ti), (a, -y + ti), (a, y - ts), (s, y - ts), (s, y), (-s, y), (-s, y - ts),
                (-a, y - ts), (-a, -y + ti), (-i, -y + ti)]
    if p.forma == "T":
        a = tw / 2
        return [(-a, -y), (a, -y), (a, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf), (-a, y - tf)]
    i = -x + tw
    if p.forma == "U":
        return [(-x, -y), (x, -y), (x, -y + tf), (i, -y + tf), (i, y - tf), (x, y - tf), (x, y), (-x, y)]
    return [(-x, -y), (x, -y), (x, -y + d), (x - tw, -y + d), (x - tw, -y + tf), (i, -y + tf), (i, y - tf),
            (x - tw, y - tf), (x - tw, y - d), (x, y - d), (x, y), (-x, y)]


# MET.33: raios que os catálogos não trazem (D-3450)
_POL = 25.4
INCLINACAO_DA_MESA_U = 1 / 6                    # 16 2/3 %, a face de dentro da mesa do perfil U padrão americano
# BP.2a: a mesa dos U próprios. Na DIN 1026-1 a espessura é a da metade da largura até 300 mm de altura, com 8 %, e a do meio do trecho
# livre acima, com 5 %; o raio de dentro é a espessura da mesa e o da ponta, a metade. A UPE (DIN 1026-2) tem mesas paralelas.
MESA_AMERICANA, MESA_UPN, MESA_PARALELA = "", "UPN", "UPE"
# raio entre as abas da cantoneira, pela aba (mm). De 2" em diante, a distância k menos a espessura das tabelas do AISC; abaixo, o r1 da
# ISO 657-1 na aba vizinha. O raio da ponta é a metade, como na ISO 657-1.
_RAIO_DA_CANTONEIRA = ((25.4, 3.5), (31.75, 5.0), (38.1, 6.0), (63.5, 6.35), (101.6, 9.525), (152.4, 12.7), (math.inf, 15.875))
PASSO_DO_ARCO = 18.0                            # graus: abaixo dos 20 em que o 3D e as vistas passam a desenhar aresta


def raio_de_concordancia(p: Perfil) -> float:
    """Raio (m) entre a alma e a mesa do W e do HP, tirado da área publicada."""
    falta = p.area * 1e-4 - (2 * p.b * p.tf + (p.h - 2 * p.tf) * p.tw) * 1e-6
    return math.sqrt(max(falta, 0.0) / (4 * (1 - math.pi / 4)))


def raio_da_cantoneira(aba: float) -> float:
    """(mm) Entre as abas da cantoneira laminada, pela largura da aba (mm)."""
    return next(r for ate, r in _RAIO_DA_CANTONEIRA if aba <= ate + 0.01)


def inclinacao_da_mesa(p: Perfil) -> float:
    """A da face de dentro da mesa do U laminado."""
    if p.mesa == MESA_UPN:
        return 0.08 if p.h <= 300 else 0.05
    return 0.0 if p.mesa == MESA_PARALELA else INCLINACAO_DA_MESA_U


def aba_inclinada(p: Perfil) -> bool:
    """O U laminado que tem a face de dentro das mesas inclinada: elas são mais finas na ponta."""
    return p.familia == U_LAMINADO and inclinacao_da_mesa(p) > 0


def espessura_da_mesa(p: Perfil, x: float) -> float:
    """(m) A do U laminado a `x` metros da face de fora da alma."""
    referencia = p.b / 2 if p.mesa == MESA_UPN and p.h <= 300 else (p.b + p.tw) / 2
    return (p.tf + inclinacao_da_mesa(p) * (referencia - 1000 * x)) / 1000


def raios(p: Perfil) -> tuple[float, float]:
    """(m) Entre a alma e a mesa, ou entre as abas, e o da ponta da mesa ou da aba; nos dobrados e nos tubos com costura, o de dentro e o
    de fora da dobra. (0, 0) nos soldados e no tubo redondo.

    No U laminado, a regra do padrão americano: a menor alma da altura mais 0,10 pol. entre a alma e a mesa e 0,6 dessa alma na ponta."""
    if p.familia == W_HP:
        return raio_de_concordancia(p), 0.0
    if p.familia == T_LAMINADO:
        return p.raio / 1000, 0.0
    if p.forma.startswith("2"):
        return raios(componente(p))
    if p.familia == CANTONEIRA:
        r = p.raio or raio_da_cantoneira(max(p.h, p.b))
        return r / 1000, min(r / 2, 0.9 * p.tf) / 1000
    if p.familia == U_LAMINADO:
        if p.mesa == MESA_UPN:
            return (p.raio or p.tf) / 1000, p.tf / 2000
        if p.mesa == MESA_PARALELA:
            return p.raio / 1000, 0.0
        if p.categoria:                                      # o próprio: a regra com a alma dele, ou o raio informado
            return (p.raio or p.tw + 0.1 * _POL) / 1000, 0.6 * p.tw / 1000
        alma = min(_n(q.split()[4]) for q in _linhas(_U_LAMINADO) if abs(_n(q.split()[2]) - p.h) < 0.01)
        return (alma + 0.1 * _POL) / 1000, 0.6 * alma / 1000
    if p.forma in ("U", "Ue", "TR"):
        return p.tw / 1000, 2 * p.tw / 1000
    return 0.0, 0.0


def contorno(p: Perfil) -> list[tuple[float, float]]:
    """Contorno anti-horário da seção real (m), com o centro da caixa na origem, alma vertical, o U aberto para +x e a cantoneira com o
    canto embaixo, à esquerda. Cada arco vai em cordas de até `PASSO_DO_ARCO`. Nos tubos e no caixão é o de fora: o furo está em `vazio`. Na
    dupla cantoneira e nos dois U pelas costas é a envolvente: os dois corpos estão em `contornos`."""
    return list(_real(p)[0])


def vazio(p: Perfil) -> list[tuple[float, float]]:
    """Contorno anti-horário do furo dos tubos e do caixão (m); vazio nas seções abertas."""
    return list(_real(p)[1])


@dataclass(frozen=True)
class Corpo:
    """Um corpo da seção: contorno e vazio anti-horários (m) e os vértices do contorno que viram linha ao longo da barra."""
    contorno: tuple[tuple[float, float], ...]
    vazio: tuple[tuple[float, float], ...] = ()
    geratrizes: frozenset[int] = frozenset()


@lru_cache(maxsize=None)
def contornos(p: Perfil) -> tuple[Corpo, ...]:
    """Os corpos da seção real, na posição de `contorno`: dois nos de `DE_COSTAS` e no par em U, na dupla cantoneira com as mesas em cima, e um nos outros."""
    if p.forma not in (*DE_COSTAS, "2LU"):
        return (Corpo(*_real(p)),)
    um, _furo, linhas = _real(componente(p))
    if p.forma == "2LU":                                     # o canto de cada uma por fora, embaixo
        n, meio = len(um), (p.b - p.h) / 2000
        return (Corpo(tuple((x - meio, y) for x, y in um), (), linhas), Corpo(tuple((-x + meio, y) for x, y in reversed(um)), (), frozenset(n - 1 - k for k in linhas)))
    n, meio = len(um), (p.b + p.folga) / 4000
    if p.forma == "2UC":
        return Corpo(tuple((-x - meio, y) for x, y in reversed(um)), (), frozenset(n - 1 - k for k in linhas)), Corpo(tuple((x + meio, y) for x, y in um), (), linhas)
    # a do lado direito: o canto passa para cima; virada de cabeça para baixo, a ordem dos pontos se inverte
    direita = tuple((x + meio, -y) for x, y in reversed(um))
    viradas = frozenset(n - 1 - k for k in linhas)
    return (Corpo(tuple((-x, y) for x, y in reversed(direita)), (), linhas), Corpo(direita, (), viradas))


@lru_cache(maxsize=None)
def pecas_do_composto(p: Perfil) -> tuple[tuple[tuple[float, float], ...], ...]:
    """O contorno (m) de cada um dos dois `componente`, no lugar dele na seção: o da esquerda e o da direita. Vazio no perfil que
    não é composto."""
    if p.forma in (*DE_COSTAS, "2LU"):
        return tuple(c.contorno for c in contornos(p))
    if not p.forma.startswith("2"):
        return ()
    um = tuple((x - p.b / 4000, y) for x, y in _real(componente(p))[0])
    return um, tuple((-x, y) for x, y in reversed(um))


def geratrizes(p: Perfil) -> frozenset[int]:
    """Os vértices do `contorno` que viram linha ao longo da barra: as quinas e onde começa e acaba cada dobra de fora. Os raios entre a alma
    e a mesa, as pontas arredondadas e o tubo redondo não têm linha: a superfície continua."""
    return _real(p)[2]


def linhas_do_lance(nome: str, n: int) -> frozenset[int] | range:
    """As `geratrizes` do pilar do perfil `nome`; todos os `n` vértices quando não é perfil ou o contorno é outro."""
    p = catalogo().get(nome)
    return geratrizes(p) if p is not None and len(_real(p)[0]) == n else range(n)


def distancia_k(p: Perfil) -> float:
    """(m) Da face de fora da mesa até onde a alma do I ou do U laminado volta a ser reta; nas outras formas, a espessura da mesa."""
    if p.forma == "2UC":
        p = componente(p)
    if p.forma == "T":
        return (p.tf + p.raio) / 1000
    if p.forma != "I" and p.familia != U_LAMINADO:
        return p.tf / 1000
    face = p.tw / 2000 if p.forma == "I" else (p.tw - p.b / 2) / 1000
    return p.h / 2000 - max(y for x, y in _real(p)[0] if abs(x - face) < 1e-9)


@lru_cache(maxsize=None)
def _real(p: Perfil) -> tuple[tuple, tuple, frozenset]:
    if p.forma in ("2U", "2Ue"):
        return _caixao(p)
    vivo, furo, (r, r2) = contorno_vivo(p), vazio_vivo(p), raios(p)
    if p.forma in (*DE_COSTAS, "2LU"):
        return tuple(vivo), (), frozenset(range(len(vivo)))
    if not r:
        return tuple(vivo), tuple(furo), frozenset(() if p.forma in ("TC", "R") else range(len(vivo)))
    if p.familia == U_LAMINADO:                              # a mesa afina da raiz à ponta
        ponta, raiz = espessura_da_mesa(p, p.b / 1000), espessura_da_mesa(p, p.tw / 1000)
        y = p.h / 2000
        vivo = [(x, {2: -y + ponta, 3: -y + raiz, 4: y - raiz, 5: y - ponta}.get(k, v)) for k, (x, v) in enumerate(vivo)]
        dentro, fora, dobras = (3, 4), (2, 5), ()
    elif p.forma == "L":
        dentro, fora, dobras = (3,), (2, 4), ()
    elif p.forma == "I":
        dentro, fora, dobras = (3, 4, 9, 10), (), ()
    elif p.forma == "T":
        dentro, fora, dobras = (2, 7), (), ()
    else:
        dentro, dobras = {"U": ((3, 4), (0, 7)), "Ue": ((4, 5, 6, 7), (0, 1, 10, 11)), "TR": ((), (0, 1, 2, 3))}[p.forma]
        fora = dobras
    pontos, linhas = _com_arcos(vivo, dict.fromkeys(dentro, r) | dict.fromkeys(fora, r2), dobras)
    return pontos, _com_arcos(furo, dict.fromkeys(range(len(furo)), r), ())[0], linhas


def _caixao(p: Perfil) -> tuple[tuple, tuple, frozenset]:
    """Os dois perfis encostados pelas pontas das mesas, com a junta em x = 0. No Ue as dobras deixam uma reentrância em cima e outra
    embaixo, onde fica a solda, e os enrijecedores entram no vazio."""
    um, _furo, linhas = _real(componente(p))
    fim = max(x for x, _y in um)
    a, b, c, d = (k for k, (x, _y) in enumerate(um) if fim - x < 1e-9)      # na junta, de baixo para cima
    esquerda = [(x - fim if k not in (a, b, c, d) else 0.0, y) for k, (x, y) in enumerate(um)]
    fora, dentro = [*range(d, len(um)), *range(a + 1)], range(c, b - 1, -1)  # o vazio, também de cima para baixo pela esquerda

    def anel(ks) -> tuple:
        meio = [esquerda[k] for k in ks]
        return (*meio, *((-x, y) for x, y in reversed(meio[1:-1])))
    n = len(fora)
    marcas = [i for i, k in enumerate(fora) if k in linhas]
    return anel(fora), anel(dentro), frozenset([*marcas, *(2 * n - 2 - i for i in marcas if 0 < i < n - 1)])


def _com_arcos(pontos, raio_em: dict[int, float], dobras) -> tuple[tuple, frozenset]:
    """(o contorno com o vértice k trocado pelo arco de raio `raio_em[k]` tangente aos dois lados, as `geratrizes` dele)."""
    saida, linhas = [], set()
    for k, (x, y) in enumerate(pontos):
        r = raio_em.get(k, 0.0)
        if r <= 0.0:
            linhas.add(len(saida))
            saida.append((x, y))
            continue
        a, b = ((q[0] - x, q[1] - y) for q in (pontos[k - 1], pontos[(k + 1) % len(pontos)]))
        a, b = ((u / math.hypot(u, v), v / math.hypot(u, v)) for u, v in (a, b))
        meio = math.acos(a[0] * b[0] + a[1] * b[1]) / 2                         # metade do ângulo entre os dois lados
        ate, fundo = r / math.tan(meio), r / math.sin(meio)                     # do vértice à tangência e ao centro
        cx, cy = (x + (a[0] + b[0]) / (2 * math.cos(meio)) * fundo, y + (a[1] + b[1]) / (2 * math.cos(meio)) * fundo)
        px, py = x + ate * a[0] - cx, y + ate * a[1] - cy
        giro = math.copysign(math.pi - 2 * meio, px * (y + ate * b[1] - cy) - py * (x + ate * b[0] - cx))
        n = max(1, math.ceil(math.degrees(abs(giro)) / PASSO_DO_ARCO - 1e-9))
        if k in dobras:
            linhas |= {len(saida), len(saida) + n}
        saida += [(cx + px * math.cos(giro * i / n) - py * math.sin(giro * i / n), cy + px * math.sin(giro * i / n) + py * math.cos(giro * i / n))
                  for i in range(n + 1)]
    return tuple(saida), frozenset(linhas)


def _circulo(raio: float, lados: int = 48) -> list[tuple[float, float]]:
    return [(raio * math.cos(2 * math.pi * k / lados), raio * math.sin(2 * math.pi * k / lados)) for k in range(lados)]


def vazio_vivo(p: Perfil) -> list[tuple[float, float]]:
    """O furo dos tubos e do caixão (m) sem os raios dos cantos nem os enrijecedores; vazio nas seções abertas."""
    x, y = p.b / 2000 - p.tw / 1000, p.h / 2000 - p.tf / 1000
    return _circulo(x) if p.forma == "TC" else [(-x, -y), (x, -y), (x, y), (-x, y)] if p.forma in ("TR", "2U", "2Ue") else []
