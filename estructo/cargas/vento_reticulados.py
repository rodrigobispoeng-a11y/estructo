"""Coeficientes do vento em barras, fios, cabos, reticulados planos e torres (VN.5, D-4091). Sem Qt; m, m/s, graus.

NBR 6123:2023: barras prismáticas de faces planas (8.1.1, Tabela 26) e circulares (8.1.2, Tabela 27), comprimento finito (8.1.3, Tabela 28), fios e cabos
(8.2, Tabela 29), reticulados planos (8.3, Figuras 12 e 13), proteção entre reticulados paralelos (8.4, Figura 14) e torres de seção quadrada e triangular
(8.5, Figuras 15 a 18 e Tabela 30). As figuras são de segmentos de reta: aqui estão os vértices, medidos na imagem (`tools/digitalizacao_ca/reticulados.py`);
nas de Reynolds, retas no eixo logarítmico."""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

from estructo.cargas.vento_cobertura import ForaDaTabela
from estructo.cargas.vento_outras_formas import _entre
from estructo.cargas.vento_redondas import REYNOLDS, reynolds

INF = math.inf
Pontos = tuple[tuple[float, float], ...]


# --- barras ----------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Perfil:
    nome: str
    coeficientes: dict[int, tuple[float, float]]          # α → (Cx, Cy) da Tabela 26
    partes: tuple[Pontos, ...]                            # a seção, em polígonos com c = 1; o vento a 0° anda com +x
    eixo: float = 0.0                                     # do eixo x da tabela em relação ao vento a 0°


def _r(x0: float, y0: float, x1: float, y1: float) -> Pontos:
    return (x0, y0), (x1, y0), (x1, y1), (x0, y1)


def _girada(pontos: Pontos, graus: float) -> Pontos:
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    return tuple((x * c - y * s, x * s + y * c) for x, y in pontos)


def _tab(cx: tuple[float, ...], cy: tuple[float, ...]) -> dict[int, tuple[float, float]]:
    return {45 * k: par for k, par in enumerate(zip(cx, cy))}


E = 0.08                                                  # espessura desenhada das chapas ÷ c
PERFIS = {
    "l_desigual": Perfil("Cantoneira de abas c e c/2", _tab((1.9, 1.8, 2.0, -1.8, -2.0), (0.95, 0.8, 1.7, -0.1, 0.1)),
                         (_r(0, 1 - E, 0.5, 1), _r(0.5 - E, 0, 0.5, 1 - E))),
    "l_de_canto": Perfil("Cantoneira de abas iguais, aberta para o vento a 0°", _tab((1.8, 2.1, -1.9, -2.0, -1.4), (1.8, 1.8, -1.0, 0.3, -1.4)),
                         (_girada(_r(0, 1 - E, 1, 1), -45), _girada(_r(1 - E, 0, 1, 1 - E), -45)), -45.0),
    "l_em_cruz": Perfil("Duas cantoneiras em cruz", _tab((1.75, 0.85, 0.1, -0.75, -1.75), (0.1, 0.85, 1.75, 0.75, -0.1)),
                        (_r(0, 0.55, 0.45, 0.55 + E), _r(0.45 - E, 0.55, 0.45, 1), _r(0.55, 0.45 - E, 1, 0.45), _r(0.55, 0, 0.55 + E, 0.45))),
    "l_duplas": Perfil("Duas cantoneiras em T, abas de 0,45c", _tab((1.6, 1.5, -0.95, -0.5, -1.5), (0.0, -0.1, 0.7, 1.05, 0.0)),
                       (_r(0, 0.55, E, 1), _r(0, 0.55, 0.45, 0.55 + E), _r(0, 0, E, 0.45), _r(0, 0.45 - E, 0.45, 0.45))),
    "t": Perfil("T de mesa c e alma 1,1c", _tab((2.0, 1.2, -1.6, -1.1, -1.7), (0.0, 0.9, 2.15, 2.4, 2.1)),
                (_r(0, 0, E, 1), _r(E, 0.5 - E / 2, 1.1, 0.5 + E / 2))),
    "u": Perfil("U de altura c e abas de 0,43c", _tab((2.05, 1.85, 0.0, -1.6, -1.8), (0.0, 0.6, 0.6, 0.4, 0.0)),
                (_r(0.43 - E, 0, 0.43, 1), _r(0, 0, 0.43 - E, E), _r(0, 1 - E, 0.43 - E, 1))),
    "caixao": Perfil("Caixão de altura c e mesas de 1,6c", _tab((1.4, 1.2, 0.0), (0.0, 1.6, 2.2)),
                     (_r(0, 0, 1.6, E), _r(0, 1 - E, 1.6, 1), _r(0.55 - E, E, 0.55, 1 - E), _r(1.05, E, 1.05 + E, 1 - E))),
    "i": Perfil("I de altura c e mesas de 0,48c", _tab((2.05, 1.95, 0.5), (0.0, 0.6, 0.9)),
                (_r(0, 0, 0.48, E), _r(0, 1 - E, 0.48, 1), _r(0.24 - E / 2, E, 0.24 + E / 2, 1 - E))),
    "h": Perfil("H de altura c e mesas c", _tab((1.6, 1.5, 0.0), (0.0, 1.5, 1.9)),
                (_r(0, 0, 1, E), _r(0, 1 - E, 1, 1), _r(0.5 - E / 2, E, 0.5 + E / 2, 1 - E))),
    "chapa": Perfil("Chapa de espessura 0,1c", _tab((2.0, 1.8, 0.0), (0.0, 0.1, 0.1)), (_r(0, 0, 0.1, 1),)),
    "retangulo": Perfil("Retângulo de c × 0,5c", _tab((2.1, 1.4, 0.0), (0.0, 0.7, 0.75)), (_r(0, 0, 0.5, 1),)),
    "quadrado": Perfil("Quadrado de lado c", _tab((2.0, 1.55, 0.0), (0.0, 1.55, 2.0)), (_r(0, 0, 1, 1),))}
DOIS_SENTIDOS = {("t", 180)}                              # Cy = ±2,1

CIRCULAR = "circular"
FIOS = {"fio_liso": ("Fio liso", (2.5e5, 1.2), (4.2e5, 0.5)), "fio_galvanizado": ("Fio galvanizado ou pintado", (2.5e5, 1.2), (4.2e5, 0.7)),
        "cabo_fino": ("Cabo torcido de fios finos, r'/d até 1/30", (2.5e4, 1.2), (4.2e4, 0.9)),
        "cabo_grosso": ("Cabo torcido de fios grossos, r'/d a partir de 1/25", (2.5e4, 1.3), (4.2e4, 1.1))}
SECOES = {CIRCULAR: "Barra ou tubo circular", **{k: p.nome for k, p in PERFIS.items()}, **{k: f[0] for k, f in FIOS.items()}}
TABELA_27 = ((4.2e5, 1.2), (8.4e5, 0.6), (2.3e6, 0.7), (INF, 0.8))                 # Re até → Ca
CRITICO = 4.2e5
ESBELTEZ_DO_FIO = 60.0
ESBELTEZES = (2.0, 5.0, 10.0, 20.0, 40.0, 50.0, 100.0)
SUBCRITICO, SUPERCRITICO, FACES_PLANAS = "subcritico", "supercritico", "planas"
TABELA_28 = {SUBCRITICO: (0.58, 0.62, 0.68, 0.74, 0.82, 0.87, 0.98), SUPERCRITICO: (0.80, 0.80, 0.82, 0.90, 0.98, 0.99, 1.0),
             FACES_PLANAS: (0.62, 0.66, 0.69, 0.81, 0.87, 0.90, 0.95)}


def fator_k(tipo: str, esbeltez: float) -> float:
    """Tabela 28; além de 100, linear no inverso da esbeltez até 1 no infinito, e abaixo de 2 o valor de 2."""
    linha = TABELA_28[tipo]
    if esbeltez <= ESBELTEZES[-1]:
        return _entre(tuple(zip(ESBELTEZES, linha)), esbeltez)
    return 1.0 + (linha[-1] - 1.0) * ESBELTEZES[-1] / esbeltez


def largura_projetada(perfil: str, alfa: float) -> float:
    """cα ÷ c: a projeção da seção na perpendicular ao vento."""
    s, c = math.sin(math.radians(alfa)), math.cos(math.radians(alfa))
    v = [y * c - x * s for parte in PERFIS[perfil].partes for x, y in parte]
    return max(v) - min(v)


def barra_circular(vk: float, d: float, esbeltez: float) -> tuple[float, float, float]:
    """(Ca, K, V) da maior força Ca·K·V² até Vk: acima do crítico, um vento mais fraco pode dar mais (8.1.3)."""
    opcoes, antes = [], 0.0
    for ate, ca in TABELA_27:
        if reynolds(vk, d) >= antes:
            opcoes.append((ca, fator_k(SUBCRITICO if ate <= CRITICO else SUPERCRITICO, esbeltez), min(vk, ate / (REYNOLDS * d))))
        antes = ate
    return max(opcoes, key=lambda o: (o[0] * o[1] * o[2] ** 2, o[2]))


def ca_do_fio(fio: str, re: float) -> float:
    return _entre(FIOS[fio][1:], re)


# --- reticulados planos ----------------------------------------------------------------------------------------------
PLANAS, CIRCULARES, MISTAS = "planas", "circulares", "mistas"
BARRAS = {PLANAS: "Faces planas: cantoneiras, U, I, chapas", CIRCULARES: "Circulares: tubos e barras redondas", MISTAS: "Planas e circulares"}
FIGURA_12: Pontos = ((0.0, 2.0), (0.3, 1.7), (0.5, 1.6), (0.7, 1.6), (0.9, 1.8), (1.0, 2.0))
ETA_EM_06 = ((0.5, 0.2), (1.0, 0.3), (2.0, 0.4), (3.0, 0.5), (4.0, 0.6), (5.0, 0.7), (6.0, 0.8), (7.0, 1.0))        # Figura 14: e/h_b → η em ϕ ≥ 0,6


@dataclass(frozen=True)
class FiguraDeReynolds:
    """Patamar, descida comum a todas as curvas e subida de cada ϕ."""
    descida: Pontos                                       # Re → Ca
    curvas: tuple[tuple[float, float, float, float], ...]  # ϕ, Ca do patamar, Ca em 2,5·10⁵ e Ca em 2·10⁶, na reta da subida

    def ca(self, fi: float, re: float) -> float:
        fi_max = self.curvas[-1][0]
        if fi > fi_max + 1e-9:
            raise ForaDaTabela(f"índice de área exposta acima de {fi_max:.1f}: a figura da norma para barras circulares não vai além".replace(".", ","))
        patamar, vale, fim = (_entre(tuple((c[0], c[k]) for c in self.curvas), fi) for k in (1, 2, 3))
        subida = _log(((2.5e5, vale), (2e6, fim)), re)
        return max(subida, min(patamar, _log(self.descida, re))) if re > self.descida[0][0] else patamar


def _log(pontos: Pontos, re: float) -> float:
    """Linear no logaritmo; as pontas seguem a última reta, menos além de 2·10⁶, onde a figura acaba."""
    re = min(re, 2e6)
    k = next((k for k in range(1, len(pontos) - 1) if re <= pontos[k][0]), len(pontos) - 1)
    (r0, c0), (r1, c1) = pontos[k - 1], pontos[k]
    return c0 + (c1 - c0) * math.log(re / r0) / math.log(r1 / r0)


FIGURA_13 = FiguraDeReynolds(((2.0e5, 1.1), (2.23e5, 0.855), (2.5e5, 0.50)), (
    (0.1, 1.1, 0.500, 0.658), (0.2, 1.1, 0.523, 0.668), (0.3, 1.1, 0.546, 0.679), (0.4, 1.1, 0.578, 0.690), (0.5, 1.1, 0.600, 0.702), (0.6, 1.1, 0.631, 0.712)))


def ca_reticulado(fi: float, re: float | None) -> float:
    """Um reticulado plano: Figura 12 (faces planas, sem Reynolds) ou 13 (barras circulares)."""
    return _entre(FIGURA_12, fi) if re is None else FIGURA_13.ca(fi, re)


def protecao(fi: float, afastamento: float) -> float:
    """η da Figura 14: retas de 1,1 em ϕ = 0 até o valor em ϕ = 0,6, nunca acima de 1. `afastamento`: e/h_b."""
    if afastamento >= 7.0:
        return 1.0
    fim = _entre(ETA_EM_06, afastamento)
    return min(1.0, 1.1 + (fim - 1.1) * min(fi, 0.6) / 0.6)


# --- torres ----------------------------------------------------------------------------------------------------------
QUADRADA, TRIANGULAR = "quadrada", "triangular"
SECOES_DA_TORRE = {QUADRADA: "Quadrada", TRIANGULAR: "Triangular equilátera"}
FIGURA_15 = {QUADRADA: ((0.0, 3.6), (0.1, 3.4), (0.2, 2.9), (0.3, 2.5), (0.5, 2.0), (0.7, 1.8), (0.8, 1.8), (1.0, 2.0)),
             TRIANGULAR: ((0.0, 3.2), (0.4, 2.0), (0.5, 1.8), (0.7, 1.7), (0.8, 1.8), (1.0, 2.0))}
KA_45 = 1.16                                                                        # Kα de 20° a 45°
FIGURA_18 = FiguraDeReynolds(((1.5e5, 1.5), (1.96e5, 1.2), (2.5e5, 0.85)), (
    (0.1, 1.5, 0.850, 1.100), (0.2, 1.5, 0.871, 1.110), (0.3, 1.5, 0.891, 1.120), (0.4, 1.5, 0.913, 1.131), (0.5, 1.5, 0.934, 1.142), (0.6, 1.5, 0.954, 1.153)))
FIGURA_17 = FiguraDeReynolds(((1.5e5, 2.4), (2.5e5, 1.2)), (
    (0.05, 2.4, 1.200, 1.450), (0.1, 2.2, 1.200, 1.450), (0.2, 2.05, 1.218, 1.500), (0.3, 1.95, 1.255, 1.575), (0.4, 1.90, 1.279, 1.625),
    (0.5, 1.88, 1.296, 1.663), (0.6, 1.85, 1.309, 1.700)))
CURVAS_16 = ((0.05, 2.3, 1.115, 1.525), (0.1, 2.1, 1.10, 1.50), (0.2, 1.85, 1.087, 1.45), (0.3, 1.65, 1.073, 1.40), (0.4, 1.55, 1.058, 1.35), (0.5, 1.45, 1.044, 1.30),
             (0.6, 1.40, 1.03, 1.25))                                               # aqui cada ϕ tem a sua descida, de 1,2·10⁵ a 2,5·10⁵


def _figura_16(fi: float, re: float) -> float:
    if fi > CURVAS_16[-1][0] + 1e-9:
        raise ForaDaTabela("índice de área exposta acima de 0,6: a figura da norma para barras circulares não vai além")
    patamar, vale, fim = (_entre(tuple((c[0], c[k]) for c in CURVAS_16), fi) for k in (1, 2, 3))
    return patamar if re <= 1.2e5 else _log(((1.2e5, patamar), (2.5e5, vale), (2e6, fim)), re)


@dataclass(frozen=True)
class VentoNaTorre:
    nome: str
    direcao: float                                        # do vento na planta, com a face I embaixo; 90° entra de frente nela
    faces: tuple[tuple[float, float], ...] | None         # Tabela 30: (n, t) ÷ Fa em cada face; None: pela proteção η


VENTOS = {
    QUADRADA: (VentoNaTorre("Vento perpendicular à face I", 90.0, None),
               VentoNaTorre("Vento pela diagonal, entre as faces I e II", 45.0, ((0.20, 0.20), (0.20, 0.20), (0.15, 0.15), (0.15, 0.15)))),
    TRIANGULAR: (VentoNaTorre("Vento perpendicular à face I", 90.0, ((0.57, 0.0), (0.11, 0.19), (0.11, 0.19))),
                 VentoNaTorre("Vento paralelo à face II", 60.0, ((0.50, 0.29), (0.0, 0.0), (0.37, 0.21))),
                 VentoNaTorre("Vento pelo vértice entre as faces I e II", 30.0, ((0.14, 0.25), (0.14, 0.25), (0.43, 0.0))))}


def faces_da_torre(vento: VentoNaTorre, fi: float) -> tuple[tuple[float, float], ...]:
    if vento.faces is not None:
        return vento.faces
    eta = protecao(fi, 1.0)                               # na quadrada, a distância entre as faces é a largura delas
    return (1 / (1 + eta), 0.0), (0.0, 0.0), (eta / (1 + eta), 0.0), (0.0, 0.0)


def ca_torre(secao: str, fi: float, re: float | None, diagonal: bool) -> float:
    """Fa = Ca·q·Ae, com Ae de uma face só. `re` None: barras de faces planas."""
    if re is None:
        return _entre(FIGURA_15[secao], fi) * (KA_45 if diagonal else 1.0)
    return FIGURA_18.ca(fi, re) if secao == TRIANGULAR else FIGURA_17.ca(fi, re) if diagonal else _figura_16(fi, re)


# --- composição ------------------------------------------------------------------------------------------------------
def misturado(ca: Callable[[float | None], float], circular: float, re: float) -> float:
    """O Ca de cada tipo de barra na proporção da área frontal dele (8.3 e 8.5). `circular`: a fração das barras circulares."""
    planas = (1.0 - circular) * ca(None) if circular < 1.0 else 0.0
    return planas + (circular * ca(re) if circular > 0.0 else 0.0)


QUEBRAS = (1.2e5, 1.5e5, 1.96e5, 2.0e5, 2.23e5, 2.5e5)         # onde as Figuras 13 e 16 a 18 mudam de reta


def pior_velocidade(ca: Callable[[float], float], d: float, vk: float, quebras: tuple[float, ...] = QUEBRAS) -> tuple[float, float]:
    """(Ca, V) do maior Ca(Re)·V² até Vk. O Ca cai de repente na mudança de regime, e aí um vento mais fraco dá mais força."""
    a, b = quebras[0], quebras[-1]
    velocidades = [vk, *(r / (REYNOLDS * d) for r in (*quebras, *(a * (b / a) ** (k / 40) for k in range(1, 40))))]
    v = max((x for x in velocidades if x <= vk), key=lambda x: (ca(reynolds(x, d)) * x ** 2, x))
    return ca(reynolds(v, d)), v
