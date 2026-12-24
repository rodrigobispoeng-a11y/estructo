"""SE.3: a fundação de um apoio (estacas ou tubulão com bloco rígido) discretizada e condensada na base do pórtico. Sem Qt.

Cada fuste é uma barra de Euler e Bernoulli com um nó por metro e as molas do solo (`profundas.Fuste`). A condensação estática
leva tudo a uma rigidez 6 × 6 no nó da base (ADR-0021), exata no meio linear; os deslocamentos do nó, resolvido o pórtico, voltam
aqui e dão os deslocamentos e os esforços de cada fuste.

Eixos do edifício, z para cima; no fuste, a profundidade cresce para baixo. Graus de liberdade: UX, UY, UZ, RX, RY, RZ. O fuste
não tem rigidez à torção própria: o RZ do bloco vem da translação das cabeças.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.interacao.profundas import Fatores, Fuste

GLS = ("UX", "UY", "UZ", "RX", "RY", "RZ")


@dataclass(frozen=True)
class Estaca:
    x: float                             # m, no edifício
    y: float
    fuste: Fuste
    engastada: bool = True               # cabeça engastada ou articulada no bloco


@dataclass(frozen=True)
class EsforcosFuste:
    """Da cabeça à ponta: deslocamentos e momentos por nó, normal e cortante por trecho."""
    z: np.ndarray                        # m abaixo da cabeça
    ux: np.ndarray                       # m
    uy: np.ndarray
    recalque: np.ndarray                 # m, para baixo
    n: np.ndarray                        # kN por trecho (len(z) − 1), compressão positiva
    vx: np.ndarray                       # kN por trecho
    vy: np.ndarray
    mx: np.ndarray                       # kN·m por nó: flexão no plano xz (EI·u″)
    my: np.ndarray                       # kN·m por nó: flexão no plano yz


def _barra(f: Fuste) -> tuple[np.ndarray, np.ndarray]:
    """(rigidez axial n × n, rigidez de flexão 2n × 2n [u, θ = du/dz por nó]) do fuste com as molas."""
    n = len(f.nos)
    axial, flexao = np.zeros((n, n)), np.zeros((2 * n, 2 * n))
    for i, (a, b) in enumerate(zip(f.nos, f.nos[1:])):
        h = b.z - a.z
        axial[i:i + 2, i:i + 2] += f.ea / h * np.array([[1.0, -1.0], [-1.0, 1.0]])
        flexao[2 * i:2 * i + 4, 2 * i:2 * i + 4] += _flexao(f.ei, h)
    for i, no in enumerate(f.nos):
        axial[i, i] += no.kz
        flexao[2 * i, 2 * i] += no.kh
        flexao[2 * i + 1, 2 * i + 1] += no.kr
    return axial, flexao


def _flexao(ei: float, h: float) -> np.ndarray:
    return ei / h ** 3 * np.array([[12.0, 6 * h, -12.0, 6 * h], [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                                   [-12.0, -6 * h, 12.0, -6 * h], [6 * h, 2 * h * h, -6 * h, 4 * h * h]])


def _condensar(k: np.ndarray, ficam: int) -> tuple[np.ndarray, np.ndarray]:
    """(rigidez nos primeiros `ficam` graus, matriz que dá os outros a partir deles)."""
    resto = -np.linalg.solve(k[ficam:, ficam:], k[ficam:, :ficam])
    return k[:ficam, :ficam] + k[:ficam, ficam:] @ resto, resto


def _cinematica(e: Estaca, no: tuple[float, float, float], z: float) -> np.ndarray:
    """(5 × 6): UX, dUX/dprofundidade, UY, dUY/dprofundidade e recalque da cabeça, pelos deslocamentos do nó (corpo rígido:
    u = U + θ × r). A inclinação para baixo é −RY no plano xz e +RX no yz."""
    rx, ry, rz = e.x - no[0], e.y - no[1], z - no[2]
    return np.array([[1.0, 0.0, 0.0, 0.0, rz, -ry], [0.0, 0.0, 0.0, 0.0, -1.0, 0.0],
                     [0.0, 1.0, 0.0, -rz, 0.0, rx], [0.0, 0.0, 0.0, 1.0, 0.0, 0.0],
                     [0.0, 0.0, -1.0, -ry, rx, 0.0]])


class Subestrutura:
    """As estacas (ou o tubulão) de um bloco rígido, com as cabeças na cota `z` (m) e o nó do pórtico em `no` (x, y, z)."""

    def __init__(self, estacas, no: tuple[float, float, float], z: float):
        if not estacas:
            raise ValueError("A fundação não tem estacas.")
        self.estacas, self.no, self.z = tuple(estacas), tuple(no), float(z)
        if any(max(max(n.kh, n.kr) for n in e.fuste.nos) <= 0.0 or max(n.kz for n in e.fuste.nos) <= 0.0 for e in estacas):
            raise ValueError("Há fuste sem mola vertical ou horizontal do solo: a fundação não se sustenta.")
        self._braco = max(1.0, *(float(np.hypot(e.x - no[0], e.y - no[1])) for e in estacas))
        self._partes = []
        self.k = np.zeros((6, 6))
        for e in self.estacas:
            axial, flexao = _barra(e.fuste)
            ka, resto_a = _condensar(axial, 1)
            kf, resto_f = _condensar(flexao, 2 if e.engastada else 1)
            if not e.engastada:                          # só a translação; o giro da cabeça sai em `resto_f`
                kf = np.array([[kf[0, 0], 0.0], [0.0, 0.0]])
            cabeca = np.zeros((5, 5))
            cabeca[:2, :2], cabeca[2:4, 2:4], cabeca[4, 4] = kf, kf, ka[0, 0]
            t = _cinematica(e, no, z)
            self.k += t.T @ cabeca @ t
            self._partes.append((t, cabeca, resto_a, resto_f))
        self.k = (self.k + self.k.T) / 2.0

    def deslocamentos(self, forcas) -> np.ndarray:
        """Do nó, com as seis forças (kN, kN·m) aplicadas nele e sem o edifício. A torção de uma estaca só (ou tubulão) em torno do
        próprio eixo não tem rigidez: passa se não houver momento nela. ValueError quando a fundação é hipostática."""
        forcas = np.asarray(forcas, dtype=float)
        d = np.array([1.0, 1.0, 1.0] + [self._braco] * 3)    # leva o giro a translação e o momento a força
        valores, vetores = np.linalg.eigh(self.k / np.outer(d, d))
        livres = valores < 1e-10 * valores[-1]
        giro, q = vetores[:, livres], forcas / d
        if np.abs(giro[2:5]).max(initial=0.0) > 1e-6 or np.linalg.norm(giro.T @ q) > 1e-6 * np.linalg.norm(q):
            raise ValueError("A fundação sozinha não absorve todos os esforços (estacas alinhadas ou uma só): faltam travamentos.")
        firmes = vetores[:, ~livres]
        return firmes @ ((firmes.T @ q) / valores[~livres]) / d

    def _planos(self, deslocamentos) -> list[tuple[np.ndarray, list[np.ndarray]]]:
        """[(recalque por nó, [u e θ = du/dz por nó, alternados, nos planos xz e yz])] de cada fuste."""
        saida = []
        for e, (t, _cabeca, resto_a, resto_f) in zip(self.estacas, self._partes):
            c = t @ np.asarray(deslocamentos, dtype=float)
            planos = [np.concatenate((c[i:i + (2 if e.engastada else 1)], resto_f @ c[i:i + (2 if e.engastada else 1)]))
                      for i in (0, 2)]
            saida.append((np.concatenate((c[4:5], resto_a @ c[4:5])), planos))
        return saida

    def deslocamentos_dos_nos(self, deslocamentos) -> list[np.ndarray]:
        """SE.7c: os seis deslocamentos globais (n × 6: UX, UY, UZ, RX, RY, RZ) dos nós de cada fuste. O RZ é o do bloco: não há torção."""
        giro = float(np.asarray(deslocamentos, dtype=float)[5])
        return [np.column_stack((x[::2], y[::2], -w, y[1::2], -x[1::2], np.full(len(w), giro)))
                for w, (x, y) in self._planos(deslocamentos)]

    def esforcos(self, deslocamentos) -> list[EsforcosFuste]:
        """Os esforços em cada fuste para os deslocamentos do nó (m e rad), na ordem das estacas."""
        saida = []
        for e, (w, planos) in zip(self.estacas, self._planos(deslocamentos)):
            zs = np.array([no.z for no in e.fuste.nos])
            hs = np.diff(zs)
            cortantes, momentos = zip(*(_vm(e.fuste.ei, hs, p) for p in planos))
            saida.append(EsforcosFuste(zs, planos[0][::2], planos[1][::2], w, -e.fuste.ea * np.diff(w) / hs, cortantes[0],
                                       cortantes[1], momentos[0], momentos[1]))
        return saida

    def reacoes(self, deslocamentos) -> np.ndarray:
        """(n × 5) forças da cabeça de cada fuste: Fx, momento no plano xz, Fy, momento no plano yz e compressão."""
        return np.array([cabeca @ t @ np.asarray(deslocamentos, dtype=float) for t, cabeca, _a, _f in self._partes])


def _vm(ei: float, hs: np.ndarray, p: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(V por trecho, M = EI·u″ por nó) do fuste no plano, pelas forças nas pontas de cada barra."""
    f = np.array([_flexao(ei, h) @ p[2 * i:2 * i + 4] for i, h in enumerate(hs)])
    return f[:, 0], np.append(-f[:, 1], f[-1, 3])


def modelos(estacas, no, z: float, fatores: Fatores) -> tuple[Subestrutura, Subestrutura]:
    """As duas fundações, com as molas mínimas e com as máximas."""
    pares = [e.fuste.minimo_e_maximo(fatores) for e in estacas]
    return tuple(Subestrutura([Estaca(e.x, e.y, p[i], e.engastada) for e, p in zip(estacas, pares)], no, z) for i in (0, 1))


def envoltoria(casos) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """{esforço: (mínimo, máximo)} ao longo de um fuste nos vários casos (combinações e os dois modelos)."""
    casos = list(casos)
    if not casos:
        raise ValueError("Sem casos para a envoltória.")
    juntos = {c: np.array([getattr(e, c) for e in casos]) for c in ("ux", "uy", "recalque", "n", "vx", "vy", "mx", "my")}
    return {c: (v.min(axis=0), v.max(axis=0)) for c, v in juntos.items()}
