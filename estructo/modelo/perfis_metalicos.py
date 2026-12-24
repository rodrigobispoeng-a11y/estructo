"""Catálogos comerciais de perfis de aço (N.8, D-2711): U laminado, W, HP e cantoneira de abas iguais da Gerdau; U simples
e U enrijecido (Ue) dobrados da série da NBR 6355. Só geometria e massa, sem cálculo estrutural e sem Qt.

Origem (consultada em 24/12/2026):
- W e HP: catálogo Gerdau de perfis estruturais, tabela de bitolas (api.aecweb.com.br, catalogo-gerdau-perfis-estruturais),
  conferido com a tabela de fabricadoprojeto.com.br.
- U laminado: página do Perfil U da Gerdau (mais.gerdau.com.br/produtos/perfil-u-viga-u), conferida com consultatecnica.com.
  O U 3" × 7,44 sai lá com mesa de 35,05 mm, que não fecha com a área publicada; aqui vale 38,05 mm, que fecha.
- Cantoneira: fabricadoprojeto.com.br, conferida com metalica.com.br (a tabela da Gerdau não se deixou ler inteira). A de
  5" × 7/16" ficou fora: a massa e a área publicadas não combinam.
- U dobrado: catálogo Marcegaglia do Brasil (setembro de 2020) e solucoesmagis.com; Ue: fabricadoprojeto.com.br.

As mesas do U laminado são inclinadas de fábrica e aqui têm espessura constante; os cantos saem vivos, sem os raios de
laminação e de dobra. A massa é sempre a publicada, nunca a do desenho.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

U_LAMINADO, U_DOBRADO, UE_DOBRADO = "U laminado Gerdau", "U simples dobrado", "U enrijecido dobrado (Ue)"
W_HP, CANTONEIRA = "W e HP Gerdau", "Cantoneira Gerdau"
FAMILIAS = (U_DOBRADO, U_LAMINADO, UE_DOBRADO, W_HP, CANTONEIRA)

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

@dataclass(frozen=True)
class Perfil:
    """Medidas em mm e massa em kg/m. `forma`: "I", "U", "Ue" ou "L" (na cantoneira h = b = aba). `area` em cm², a
    publicada (0 = a fonte só traz a massa)."""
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


def _n(texto: str) -> float:
    return float(texto.replace(",", "."))


def _linhas(tabela: str) -> list[str]:
    return [t.strip() for t in tabela.split("|")]


@lru_cache(maxsize=1)
def catalogo() -> dict[str, Perfil]:
    """Todos os perfis pelo nome, na ordem de `FAMILIAS` e das tabelas."""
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
    return {p.nome: p for p in lista}


def perfil(nome: str) -> Perfil:
    p = catalogo().get(nome)
    if p is None:
        raise ValueError(f"perfil fora do catálogo: {nome or 'vazio'}")
    return p


# listas que um parâmetro pode oferecer (`Parametro.lista`)
QUADRADO, REAIS = "Perfil quadrado", "Perfis reais"
_FAMILIAS_DA_LISTA = {"perfis": FAMILIAS, "perfis dos banzos": (U_DOBRADO, U_LAMINADO, UE_DOBRADO, W_HP),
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
    if p.forma == "L":
        return [(-x, -x + tw, -y, y), (-x, x, -y, -y + tf)]
    alma = (-tw / 2, tw / 2, -y, y) if p.forma == "I" else (-x, -x + tw, -y, y)
    r = [alma, (-x, x, -y, -y + tf), (-x, x, y - tf, y)]
    return r + ([(x - tw, x, -y, -y + d), (x - tw, x, y - d, y)] if p.forma == "Ue" else [])


def contorno(p: Perfil) -> list[tuple[float, float]]:
    """Contorno anti-horário da seção (m), na posição de `retangulos`."""
    x, y, tw, tf, d = p.b / 2000, p.h / 2000, p.tw / 1000, p.tf / 1000, p.enrijecedor / 1000
    if p.forma == "L":
        return [(-x, -y), (x, -y), (x, -y + tf), (-x + tw, -y + tf), (-x + tw, y), (-x, y)]
    if p.forma == "I":
        a = tw / 2
        return [(-x, -y), (x, -y), (x, -y + tf), (a, -y + tf), (a, y - tf), (x, y - tf), (x, y), (-x, y), (-x, y - tf),
                (-a, y - tf), (-a, -y + tf), (-x, -y + tf)]
    i = -x + tw
    if p.forma == "U":
        return [(-x, -y), (x, -y), (x, -y + tf), (i, -y + tf), (i, y - tf), (x, y - tf), (x, y), (-x, y)]
    return [(-x, -y), (x, -y), (x, -y + d), (x - tw, -y + d), (x - tw, -y + tf), (i, -y + tf), (i, y - tf),
            (x - tw, y - tf), (x - tw, y - d), (x, y - d), (x, y), (-x, y)]
