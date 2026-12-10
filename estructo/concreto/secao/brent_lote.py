"""Método de Brent (raiz num intervalo com troca de sinal) em passo travado, para resolver várias equações ao mesmo
tempo com uma avaliação conjunta por passo (M5c, 10/12/2026: as 25 direções da varredura do ELU integram os planos de
todas as direções numa conta só, `integracao.resultantes_varios`).

Porta linha a linha do `brentq` do SciPy (`scipy/optimize/Zeros/brentq.c`, licença BSD-3; algoritmo de
R. P. Brent, *Algorithms for Minimization Without Derivatives*, Prentice-Hall, 1973, cap. 4): as mesmas operações em
ponto flutuante, na mesma ordem, logo a mesma sequência de abscissas e a mesma raiz, bit a bit, que
`scipy.optimize.brentq(f, a, b, xtol, rtol, maxiter)` (conferido em `tests/test_brent_lote.py`). Só muda quem avalia f:
o chamador pede `proximo()`, avalia todos os pedidos juntos e devolve com `receber()`.
"""
from __future__ import annotations

import math

RTOL_PADRAO = 4.0 * 2.220446049250313e-16      # o `_rtol` do scipy.optimize (4 eps)


def _sinal_negativo(x: float) -> bool:
    """`signbit` do C (−0,0 conta como negativo)."""
    return math.copysign(1.0, x) < 0.0


class Brent:
    """Uma busca de raiz de f em [a, b], com f(a) e f(b) já conhecidos (de sinais opostos ou um deles nulo)."""

    __slots__ = (
        "fblk",
        "fcur",
        "fpre",
        "iteracoes",
        "maxiter",
        "raiz",
        "rtol",
        "scur",
        "spre",
        "xblk",
        "xcur",
        "xpre",
        "xtol",
    )

    def __init__(self, a: float, b: float, fa: float, fb: float, xtol: float, rtol: float = RTOL_PADRAO,
                 maxiter: int = 100):
        if xtol <= 0:
            raise ValueError(f"xtol pequeno demais ({xtol:g} <= 0)")
        if rtol < RTOL_PADRAO:
            raise ValueError(f"rtol pequeno demais ({rtol:g} < {RTOL_PADRAO:g})")
        self.xtol, self.rtol, self.maxiter = xtol, rtol, maxiter
        self.xpre, self.xcur = float(a), float(b)
        self.fpre, self.fcur = self._valor(fa), self._valor(fb)
        self.xblk = self.fblk = self.spre = self.scur = 0.0
        self.iteracoes = 0
        self.raiz: float | None = None
        if self.fpre == 0:
            self.raiz = self.xpre
        elif self.fcur == 0:
            self.raiz = self.xcur
        elif _sinal_negativo(self.fpre) == _sinal_negativo(self.fcur):
            raise ValueError("f(a) e f(b) precisam ter sinais diferentes")

    @staticmethod
    def _valor(f: float) -> float:
        f = float(f)
        if math.isnan(f):                    # o scipy recusa NaN (`_wrap_nan_raise`)
            raise ValueError("a função devolveu NaN")
        return f

    def proximo(self) -> float | None:
        """Abscissa em que f precisa ser avaliada agora, ou None quando a raiz já está em `raiz`."""
        if self.raiz is not None:
            return None
        if self.iteracoes >= self.maxiter:
            raise RuntimeError(f"Brent não convergiu em {self.maxiter} iterações")
        self.iteracoes += 1
        xpre, xcur, xblk = self.xpre, self.xcur, self.xblk
        fpre, fcur, fblk = self.fpre, self.fcur, self.fblk
        spre, scur = self.spre, self.scur
        if fpre != 0 and fcur != 0 and _sinal_negativo(fpre) != _sinal_negativo(fcur):
            xblk, fblk = xpre, fpre
            spre = scur = xcur - xpre
        if abs(fblk) < abs(fcur):
            xpre, xcur, xblk = xcur, xblk, xcur
            fpre, fcur, fblk = fcur, fblk, fcur
        delta = (self.xtol + self.rtol * abs(xcur)) / 2
        sbis = (xblk - xcur) / 2
        if fcur == 0 or abs(sbis) < delta:
            self.raiz = xcur
            return None
        if abs(spre) > delta and abs(fcur) < abs(fpre):
            if xpre == xblk:                 # interpolação linear
                stry = -fcur * (xcur - xpre) / (fcur - fpre)
            else:                            # interpolação quadrática inversa
                dpre = (fpre - fcur) / (xpre - xcur)
                dblk = (fblk - fcur) / (xblk - xcur)
                stry = -fcur * (fblk * dblk - fpre * dpre) / (dblk * dpre * (fblk - fpre))
            if 2 * abs(stry) < min(abs(spre), 3 * abs(sbis) - delta):
                spre, scur = scur, stry      # passo curto bom
            else:
                spre = scur = sbis           # bisseção
        else:
            spre = scur = sbis               # bisseção
        xpre, fpre = xcur, fcur
        if abs(scur) > delta:
            xcur += scur
        else:
            xcur += delta if sbis > 0 else -delta
        self.xpre, self.xcur, self.xblk = xpre, xcur, xblk
        self.fpre, self.fblk = fpre, fblk
        self.spre, self.scur = spre, scur
        return xcur

    def receber(self, f: float) -> None:
        """Valor de f na abscissa devolvida pelo último `proximo()`."""
        self.fcur = self._valor(f)


def brent(f, a: float, b: float, xtol: float, rtol: float = RTOL_PADRAO, maxiter: int = 100) -> float:
    """Uma raiz só, avaliando f na hora (mesmo resultado de `scipy.optimize.brentq`)."""
    s = Brent(a, b, f(a), f(b), xtol, rtol, maxiter)
    while (x := s.proximo()) is not None:
        s.receber(f(x))
    return s.raiz
