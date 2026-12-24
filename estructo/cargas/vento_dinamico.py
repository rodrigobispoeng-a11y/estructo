"""Resposta dinâmica na direção do vento pela NBR 6123:2023, seção 9 (DIN.1 a DIN.3, 24/12/2026). Sem Qt; só números e
fórmulas, nenhum texto da norma. m, t, s, Hz, kN, kN/m², m/s².

- Velocidade de projeto, 9.2: Vp = 0,69·V0·S1·S3 (10 min, a 10 m do terreno). Pressão q0 = 0,613·Vp² (N/m²).
- Modelo discreto, 9.4.2 e 9.4.3: no nível i, com a área de influência Ai, o coeficiente de arrasto Cai, a massa mi e a
  amplitude xi do modo, a força média X̄i = q0·bm²·Cai·Ai·(zi/zr)^(2p) e a flutuante X̂i = FH·ψi·xi, com ψi = mi/m0,
  βi = Cai·(Ai/A0)·(zi/zr)^p e FH = q0·bm²·A0·Σβi·xi/Σψi·xi²·ξ. As referências m0 e A0 se cancelam. p e bm: Tabela 32.
- Fator ξ do 1º modo: Figuras 20 a 24 (terreno, ζ, h, ℓ1/h e Vp/(f·L), L = 1800 m); do 2º modo, o da mesma figura com a
  frequência do 2º modo vezes C2 (Figura 25). Curvas digitalizadas: `normas/dados/xi-nbr6123-2023.json` (roteiro e
  conferência em `tools/digitalizacao_xi/`, D-2760), com a leitura a 0,5 % da faixa do gráfico.
- Combinação dos modos, 9.4.4: raiz da soma dos quadrados dos efeitos.
- Conforto, 9.6: aceleração a = 4π²·f²·u, com u o deslocamento da parcela flutuante, para o vento de um ano
  (S3 = 0,54); limite 0,01·kc·f^(−0,445) m/s², kc = 4,08 (residencial) ou 6,12 (comercial), de 0,06 a 1 Hz.

Interpolação de ξ (D-2760; 9.4.3 manda interpolar e não diz como): Vp/(f·L) linear entre os pontos da curva; ℓ1/h linear
entre as três larguras de cada altura (acima da maior, vale a da maior); ln h entre as alturas (abaixo de 25 m, a de 25 m,
a maior; acima de 200 m a seção 9 não se aplica); ζ com ξ² linear em 1/ζ (a parcela ressonante varia com 1/ζ, Davenport),
que também extrapola abaixo de 1 %; acima de 2 % vale a de 2 %, a favor da segurança. Fora do eixo: abaixo de 0,01 vale
0,01; acima de 0,15 a reta dos últimos pontos, com aviso.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

ARQUIVO_XI = Path(__file__).resolve().parents[1] / "normas" / "dados" / "xi-nbr6123-2023.json"
L_REF = 1800.0                                          # m
ZR = 10.0                                               # m
# NBR 6123:2023, Tabela 32: (p, bm)
TABELA_32 = {"I": (0.095, 1.23), "II": (0.15, 1.00), "III": (0.185, 0.86), "IV": (0.23, 0.71), "V": (0.31, 0.50)}
# ℓ1/h das três curvas de cada altura nas Figuras 20 a 24 (cheia, tracejada, pontilhada)
LARGURAS = {25: (0.0, 0.5, 1.0), 50: (0.0, 0.3, 0.8), 100: (0.0, 0.2, 0.6), 200: (0.0, 0.1, 0.4)}
S3_CONFORTO = 0.54                                      # 9.6.2: vento de um ano de recorrência
KC = {"residencial": 4.08, "comercial": 6.12}           # 9.6.2
FAIXA_CONFORTO = (0.06, 1.0)                            # Hz
F_MINIMA, H_MAXIMA = 0.2, 200.0                         # 9.1
# Escala de percepção de Bachmann et al. (Vibration Problems in Structures, Birkhäuser, 1995): frações de g arredondadas a
# 0,05, 0,15, 0,5 e 1,5 m/s²
PERCEPCAO = ((0.05, "Imperceptível"), (0.15, "Perceptível"), (0.5, "Incômoda"), (1.5, "Muito incômoda"),
             (math.inf, "Intolerável"))


def velocidade_de_projeto(v0: float, s1: float, s3: float) -> float:
    """Vp (m/s), 9.2."""
    return 0.69 * v0 * s1 * s3


def q0(vp: float) -> float:
    """Pressão de referência (kN/m²): 0,613·Vp² N/m²."""
    return 0.613 * vp ** 2 / 1000.0


@lru_cache(maxsize=1)
def _dados() -> dict:
    d = json.loads(ARQUIVO_XI.read_text(encoding="utf-8"))
    return {"x": np.array(d["x"]), "c2": {int(h): np.array(v) for h, v in d["c2"].items()},
            "xi": {c: {int(z): {int(h): np.array(v) for h, v in hs.items()} for z, hs in zs.items()}
                   for c, zs in d["xi"].items()}}


def _no_eixo(x: float, ys: np.ndarray) -> float:
    xs = _dados()["x"]
    if x > xs[-1]:
        return float(ys[-1] + (ys[-1] - ys[-5]) / (xs[-1] - xs[-5]) * (x - xs[-1]))
    return float(np.interp(x, xs, ys))


def _entre_alturas(h: float, valor) -> float:
    hs = sorted(LARGURAS)
    return float(np.interp(math.log(max(h, 1e-9)), [math.log(k) for k in hs], [valor(k) for k in hs]))


def fator_xi(categoria: str, zeta: float, x: float, h: float, l1: float, modo: int = 1) -> float:
    """ξ das Figuras 20 a 24 (× C2 da Figura 25 no 2º modo). `x` = Vp/(f·L); `zeta` em fração (0,02 = 2 %)."""
    if categoria not in TABELA_32:
        raise ValueError(f"categoria de rugosidade desconhecida: {categoria!r}")
    if not (zeta > 0.0 and x > 0.0 and h > 0.0 and l1 >= 0.0):
        raise ValueError("fator dinâmico: ζ, Vp/(f·L) e h têm de ser positivos")
    d = _dados()

    def curva(z, hk):
        return float(np.interp(l1 / h, LARGURAS[hk], [_no_eixo(x, ys) for ys in d["xi"][categoria][z][hk]]))
    um, dois = (_entre_alturas(h, lambda k, z=z: curva(z, k)) for z in (1, 2))
    z = min(zeta, 0.02)
    b = (um ** 2 - dois ** 2) / (100.0 - 50.0)                       # ξ² = a + b/ζ
    xi = math.sqrt(dois ** 2 + b * (1.0 / z - 50.0))
    return xi * (_entre_alturas(h, lambda k: _no_eixo(x, d["c2"][k])) if modo == 2 else 1.0)


@dataclass(frozen=True)
class Nivel:
    """Um nível do modelo discreto (Figura 19)."""
    z: float          # m, sobre o terreno
    ca_a: float       # m², Cai·Ai
    massa: float      # t
    x: float          # amplitude do modo na direção do vento


@dataclass(frozen=True)
class RespostaDinamica:
    vp: float                          # m/s
    f: float                           # Hz
    vp_fl: float                       # Vp/(f·L)
    xi: float
    medias: tuple[float, ...]          # X̄i, kN
    flutuantes: tuple[float, ...]      # X̂i, kN
    deslocamentos: tuple[float, ...]   # m, de X̂ (ui = X̂i/(4π²f²·mi))
    aceleracoes: tuple[float, ...]     # m/s², 9.6.1
    avisos: tuple[str, ...] = ()

    @property
    def forcas(self) -> tuple[float, ...]:
        return tuple(a + b for a, b in zip(self.medias, self.flutuantes))


def resposta(niveis, f: float, vp: float, categoria: str, zeta: float, h: float, l1: float,
             modo: int = 1) -> RespostaDinamica:
    """Modelo discreto de 9.4.3 num modo de frequência `f` (Hz). As amplitudes podem ter qualquer escala e sinal (as
    flutuantes saem no sentido do vento no topo). u de X̂: no modo, a força X̂i = mi·xi·K dá ui = xi·K/ω²."""
    if f <= 0.0 or not niveis:
        raise ValueError("resposta dinâmica: sem frequência ou sem níveis")
    p, bm = TABELA_32[categoria]
    base = q0(vp) * bm ** 2
    vp_fl = vp / (f * L_REF)
    xi = fator_xi(categoria, zeta, vp_fl, h, l1, modo)
    numerador = sum(n.ca_a * (n.z / ZR) ** p * n.x for n in niveis)
    generalizada = sum(n.massa * n.x ** 2 for n in niveis)
    if generalizada <= 0.0:
        raise ValueError("resposta dinâmica: modo sem massa na direção do vento")
    k = abs(base * numerador / generalizada * xi)
    sinal = -1.0 if max(niveis, key=lambda n: n.z).x < 0.0 else 1.0
    w2 = (2.0 * math.pi * f) ** 2
    acel = [sinal * k * n.x for n in niveis]
    avisos = [] if vp_fl <= 0.15 else [f"DIN-EIXO: Vp/(f·L) = {vp_fl:.3f}".replace(".", ",") + " acima de 0,15, o fim das Figuras 20 a 24"]
    return RespostaDinamica(vp, f, vp_fl, xi, tuple(base * n.ca_a * (n.z / ZR) ** (2 * p) for n in niveis),
                            tuple(n.massa * a for n, a in zip(niveis, acel)), tuple(a / w2 for a in acel),
                            tuple(acel), tuple(avisos))


def limites_de_aplicacao(f: float, h: float) -> list[str]:
    """Os limites de 9.1 que o edifício passa (vazio = a seção 9 se aplica pela frequência e pela altura)."""
    fora = []
    if f < F_MINIMA:
        fora.append(f"frequência fundamental {f:.3f} Hz abaixo de 0,2 Hz".replace(".", ","))
    if h > H_MAXIMA:
        fora.append(f"altura {h:.1f} m acima de 200 m".replace(".", ","))
    return fora


def aceleracao_limite(f: float, uso: str = "residencial") -> float:
    """Aceleração-limite de conforto (m/s²), 9.6.2; fora de 0,06 a 1 Hz, a do extremo da faixa."""
    lo, hi = FAIXA_CONFORTO
    return 0.01 * KC[uso] * min(max(f, lo), hi) ** -0.445


def percepcao(a: float) -> str:
    """Percepção humana da aceleração `a` (m/s²), escala de Bachmann."""
    return next(nome for lim, nome in PERCEPCAO if abs(a) < lim)


__all__ = ["KC", "L_REF", "LARGURAS", "PERCEPCAO", "S3_CONFORTO", "TABELA_32", "ZR", "Nivel", "RespostaDinamica",
           "aceleracao_limite", "fator_xi", "limites_de_aplicacao", "percepcao", "q0", "resposta",
           "velocidade_de_projeto"]
