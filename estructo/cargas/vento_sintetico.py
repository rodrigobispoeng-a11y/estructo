"""Vento sintético no tempo (DIN.4, 24/12/2026): método de Mário Franco (*Direct along-wind dynamic analysis of tall
structures*, Boletim Técnico BT/PEF-9303, EPUSP, 1993), ferramenta de estudo ao lado da resposta da NBR 6123:2023, seção 9.
Sem Qt; m, t, s, Hz, kN.

1. A força de cada nível tem a parcela média (10 min) e a flutuante F' = (rajada de 3 s) − (média).
2. F' é a soma de 11 harmônicos de fases aleatórias; o 4º tem a frequência do modo fundamental e os outros, as dela × 2 ou
   ÷ 2 em sequência: f_k = f1·2^(4 − k).
3. O peso de cada um é Ck = √(2·∫S(n) dn), do meio (geométrico) da faixa anterior ao da seguinte, com o espectro de
   Davenport: n·S(n)/u*² = 4·x²/(1 + x²)^(4/3), x = 1220·n/U0. A primitiva é fechada: ∫S dn = −6·(1 + x²)^(−1/3)·u*².
   Os pesos são divididos pela soma; do ressonante sai metade, um quarto para cada vizinho.
4. Correlação na altura: a rajada k tem um centro zc e a pressão cai com a distância. Linear (triângulo), ρ = 1 −
   |z − zc|/Δz0k com Δz0k = 2·U0/(7·f_k), ou exponencial, ρ = e^(−7·|z − zc|·f_k/U0); as duas têm a mesma área. O centro é o
   nível em que a resposta do modo fundamental na rajada ressonante é a maior.
5. Resposta permanente por superposição modal: qj'' + 2·ζ·ωj·qj' + ωj²·qj = Σ Pjk·cos(ωk·t − θk). Os harmônicos têm período comum
   128/f1: o máximo de um período é o de qualquer duração maior.
6. Com vários sorteios de fases, o valor característico é média + 1,65·desvio-padrão dos máximos (95 %).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

HARMONICOS, RESSONANTE = 11, 4
SORTEIOS = 20
LINEAR, EXPONENCIAL = "linear", "exponencial"


def frequencias(f1: float) -> np.ndarray:
    return np.array([f1 * 2.0 ** (RESSONANTE - k) for k in range(1, HARMONICOS + 1)])


def pesos(f1: float, u0: float) -> np.ndarray:
    """Ck/ΣCk com a redução do ressonante; `u0`: velocidade média de 10 min a 10 m, em terreno aberto (o Vp da norma, m/s)."""
    f = frequencias(f1)

    def primitiva(n):
        return -6.0 * (1.0 + (1220.0 * n / u0) ** 2) ** (-1.0 / 3.0)
    c = np.sqrt(2.0 * (primitiva(f * math.sqrt(2.0)) - primitiva(f / math.sqrt(2.0))))
    c /= c.sum()
    r = RESSONANTE - 1
    c[r - 1] += c[r] / 4.0
    c[r + 1] += c[r] / 4.0
    c[r] /= 2.0
    return c


def correlacao(z, zc: float, f, u0: float, tipo: str = LINEAR) -> np.ndarray:
    """ρ (níveis × harmônicos)."""
    d = np.abs(np.asarray(z, float)[:, None] - zc) * 7.0 * np.asarray(f, float)[None, :] / u0
    return np.maximum(0.0, 1.0 - d / 2.0) if tipo == LINEAR else np.exp(-d)


@dataclass(frozen=True)
class RespostaSintetica:
    centro: float                             # m, altura do centro das rajadas
    pesos: tuple[float, ...]
    frequencias: tuple[float, ...]            # Hz
    aceleracao: tuple[float, float]           # m/s², característica (X, Y), a maior dos níveis
    deslocamento: tuple[float, float]         # m, característico da parcela flutuante (X, Y), o maior dos níveis
    maximos: tuple[tuple[float, float], ...]  # aceleração máxima (X, Y) de cada sorteio


def resposta(z, flutuantes, direcao, modos, zeta: float, u0: float, fundamental: int = 0, tipo: str = LINEAR,
             sorteios: int = SORTEIOS, semente: int = 1) -> RespostaSintetica:
    """`z` e `flutuantes`: altura (m) e F' (kN) de cada nível; `direcao`: (cos, sen) do vento; `modos`: [(f em Hz, massa
    generalizada em t, amplitudes (nível × 2) em X e Y)]; `fundamental`: o índice do modo que dá f1."""
    z, F = np.asarray(z, float), np.asarray(flutuantes, float)
    d = np.asarray(direcao, float)
    f1 = modos[fundamental][0]
    fk, ck = frequencias(f1), pesos(f1, u0)
    wk = 2.0 * math.pi * fk
    formas = [np.asarray(m[2], float) for m in modos]
    r = RESSONANTE - 1

    def modal(j, zc):
        return ((formas[j] @ d) * F) @ correlacao(z, zc, fk, u0, tipo) * ck           # Pjk, kN
    zc = float(max(z, key=lambda c: abs(modal(fundamental, c)[r])))
    # amplitude complexa do deslocamento de cada nível, direção e harmônico
    U = np.zeros((len(z), 2, HARMONICOS), complex)
    for j, (f, massa, _x) in enumerate(modos):
        w = 2.0 * math.pi * f
        q = modal(j, zc) / massa / (w * w - wk * wk + 2j * zeta * w * wk)
        U += formas[j][:, :, None] * q[None, None, :]
    A = -U * wk * wk
    # um período comum (128/f1) com 16 pontos por ciclo do harmônico mais rápido (8·f1)
    t = np.arange(128 * 8 * 16) / (8 * 16 * f1)
    rng = np.random.default_rng(semente)
    acel, desl = [], []
    onda = np.exp(1j * np.outer(wk, t))
    for _ in range(max(int(sorteios), 1)):
        fase = np.exp(-1j * rng.uniform(0.0, 2.0 * math.pi, HARMONICOS))[:, None] * onda
        for amp, destino in ((A, acel), (U, desl)):
            picos = [max(float(np.abs((linha[None, :] @ fase).real).max()) if np.any(linha) else 0.0
                         for linha in amp[:, eixo, :]) for eixo in (0, 1)]
            destino.append(picos)

    def caracteristico(v):
        v = np.array(v)
        return tuple(float(x) for x in v.mean(axis=0) + 1.65 * (v.std(axis=0, ddof=1) if len(v) > 1 else 0.0))
    return RespostaSintetica(zc, tuple(map(float, ck)), tuple(map(float, fk)), caracteristico(acel),
                             caracteristico(desl), tuple(map(tuple, acel)))


__all__ = ["EXPONENCIAL", "HARMONICOS", "LINEAR", "RESSONANTE", "SORTEIOS", "RespostaSintetica", "correlacao",
           "frequencias", "pesos", "resposta"]
