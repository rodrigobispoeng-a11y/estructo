"""SE.3: a fundação de um apoio (estacas ou tubulão, com bloco rígido ou em malha) discretizada e condensada na base do pórtico. Sem Qt.

Cada fuste é uma barra de Euler e Bernoulli com um nó por metro e as molas do solo (`profundas.Fuste`). A condensação estática
leva tudo a uma rigidez 6 × 6 no nó da base (ADR-0021), exata no meio linear; os deslocamentos do nó, resolvido o pórtico, voltam
aqui e dão os deslocamentos e os esforços de cada fuste.

Eixos do edifício, z para cima; no fuste, a profundidade cresce para baixo. Graus de liberdade: UX, UY, UZ, RX, RY, RZ. O fuste
não tem rigidez à torção própria: o RZ do bloco vem da translação das cabeças.

SE.3c: com a `malha` do bloco flexível (`bloco_flexivel`), as cabeças seguem o nó pela condensação da malha com as estacas, no lugar do corpo
rígido. O peso do bloco espalhado nela desloca as cabeças mesmo com o nó parado: os deslocamentos do nó ganham mais um termo no fim, o peso (kN).

SE.3f3: a malha pode ter um nó de ligação por pilar do bloco. A rigidez, os deslocamentos e as forças «do nó» são então os seis de cada um, em seguida.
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
    """As estacas (ou o tubulão) de um bloco, com as cabeças na cota `z` (m) e o nó do pórtico em `no` (x, y, z). `malha`: a do bloco flexível,
    com as mesmas estacas e cota e um ou mais nós de ligação, `no` entre eles; sem ela, bloco rígido."""

    def __init__(self, estacas, no: tuple[float, float, float], z: float, malha=None):
        if not estacas:
            raise ValueError("A fundação não tem estacas.")
        self.estacas, self.no, self.z = tuple(estacas), tuple(no), float(z)
        if any(max(max(n.kh, n.kr) for n in e.fuste.nos) <= 0.0 or max(n.kz for n in e.fuste.nos) <= 0.0 for e in estacas):
            raise ValueError("Há fuste sem mola vertical ou horizontal do solo: a fundação não se sustenta.")
        self._braco = max(1.0, *(float(np.hypot(e.x - no[0], e.y - no[1])) for e in estacas))
        self.malha = malha
        self.nos = (self.no,) if malha is None else tuple(tuple(map(float, q)) for q in malha.nos[:malha.pilares])
        self._gl = 6 * len(self.nos)
        partes = []
        for e in self.estacas:
            axial, flexao = _barra(e.fuste)
            ka, resto_a = _condensar(axial, 1)
            kf, resto_f = _condensar(flexao, 2 if e.engastada else 1)
            if not e.engastada:                          # só a translação; o giro da cabeça sai em `resto_f`
                kf = np.array([[kf[0, 0], 0.0], [0.0, 0.0]])
            cabeca = np.zeros((5, 5))
            cabeca[:2, :2], cabeca[2:4, 2:4], cabeca[4, 4] = kf, kf, ka[0, 0]
            partes.append((cabeca, resto_a, resto_f))
        if malha is None:
            cinematicas = [_cinematica(e, no, z) for e in self.estacas]
            self.k = np.zeros((6, 6))
            for t, (cabeca, *_r) in zip(cinematicas, partes):
                self.k += t.T @ cabeca @ t
        else:
            cinematicas = self._com_a_malha([cabeca for cabeca, *_r in partes])
        self.k = (self.k + self.k.T) / 2.0
        self._partes = [(t, *p) for t, p in zip(cinematicas, partes)]

    def _com_a_malha(self, cabecas) -> list[np.ndarray]:
        """[a matriz de cada estaca: o de `_cinematica` pelos deslocamentos dos nós e o peso do bloco]. Guarda a rigidez nos nós, os deslocamentos
        das cabeças (6 por estaca) e as forças do peso unitário levadas aos nós."""
        m, r = self.malha, self._gl
        if m.estacas != len(self.estacas):
            raise ValueError("A malha do bloco não é a destas estacas.")
        k = m.k.copy()
        proprias = [_cinematica(e, (e.x, e.y, self.z), self.z) for e in self.estacas]
        for i, (s, cabeca) in enumerate(zip(proprias, cabecas), len(self.nos)):
            k[6 * i:6 * i + 6, 6 * i:6 * i + 6] += s.T @ cabeca @ s
        self._cabecas = np.linalg.solve(k[r:, r:], np.column_stack((-k[r:, :r], m.f[r:])))
        self.k = k[:r, :r] + k[:r, r:] @ self._cabecas[:, :r]
        self._peso = m.f[:r] + self._cabecas[:, :r].T @ m.f[r:]
        return [s @ self._cabecas[6 * i:6 * i + 6] for i, s in enumerate(proprias)]

    def estado(self, deslocamentos) -> np.ndarray:
        """Os deslocamentos do nó no tamanho que a fundação lê: com o termo do peso do bloco (0 se não veio) no bloco flexível."""
        u = np.asarray(deslocamentos, dtype=float)
        return np.append(u, 0.0) if self.malha is not None and len(u) == self._gl else u

    def deslocamentos_do_peso(self, peso: float) -> np.ndarray:
        """Do nó, com o peso do bloco (kN) e a fundação solta do edifício: no centro das cabeças do bloco rígido, espalhado na malha do flexível."""
        if self.malha is not None:
            return np.append(self.deslocamentos(peso * self._peso), peso)
        x = sum(e.x for e in self.estacas) / len(self.estacas) - self.no[0]
        y = sum(e.y for e in self.estacas) / len(self.estacas) - self.no[1]
        return self.deslocamentos((0.0, 0.0, -peso, -y * peso, x * peso, 0.0))

    def deslocamentos_da_malha(self, deslocamentos) -> np.ndarray:
        """Os seis deslocamentos globais (n × 6) dos nós da `malha`, na ordem dela."""
        u = self.estado(deslocamentos)
        return self.malha.deslocamentos(np.concatenate((u[:-1], self._cabecas @ u)), u[-1])

    def deslocamentos(self, forcas) -> np.ndarray:
        """Do nó, com as seis forças (kN, kN·m) aplicadas em cada um e sem o edifício. A torção de uma estaca só (ou tubulão) em torno do
        próprio eixo não tem rigidez: passa se não houver momento nela. ValueError quando a fundação é hipostática."""
        forcas = np.asarray(forcas, dtype=float)
        d = np.array(([1.0, 1.0, 1.0] + [self._braco] * 3) * len(self.nos))    # leva o giro a translação e o momento a força
        valores, vetores = np.linalg.eigh(self.k / np.outer(d, d))
        livres = valores < 1e-10 * valores[-1]
        giro, q = vetores[:, livres], forcas / d
        if np.abs(giro.reshape(len(self.nos), 6, -1)[:, 2:5]).max(initial=0.0) > 1e-6 or np.linalg.norm(giro.T @ q) > 1e-6 * np.linalg.norm(q):
            raise ValueError("A fundação sozinha não absorve todos os esforços (estacas alinhadas ou uma só): faltam travamentos.")
        firmes = vetores[:, ~livres]
        return firmes @ ((firmes.T @ q) / valores[~livres]) / d

    def _planos(self, deslocamentos) -> list[tuple[np.ndarray, list[np.ndarray]]]:
        """[(recalque por nó, [u e θ = du/dz por nó, alternados, nos planos xz e yz])] de cada fuste."""
        saida = []
        for e, (t, _cabeca, resto_a, resto_f) in zip(self.estacas, self._partes):
            c = t @ self.estado(deslocamentos)
            planos = [np.concatenate((c[i:i + (2 if e.engastada else 1)], resto_f @ c[i:i + (2 if e.engastada else 1)]))
                      for i in (0, 2)]
            saida.append((np.concatenate((c[4:5], resto_a @ c[4:5])), planos))
        return saida

    def deslocamentos_dos_nos(self, deslocamentos) -> list[np.ndarray]:
        """SE.7c: os seis deslocamentos globais (n × 6: UX, UY, UZ, RX, RY, RZ) dos nós de cada fuste. O RZ é o do bloco na cabeça: não há torção."""
        u = self.estado(deslocamentos)
        giros = [u[5]] * len(self.estacas) if self.malha is None else self._cabecas[5::6] @ u
        return [np.column_stack((x[::2], y[::2], -w, y[1::2], -x[1::2], np.full(len(w), float(giro))))
                for giro, (w, (x, y)) in zip(giros, self._planos(deslocamentos))]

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
        return np.array([cabeca @ t @ self.estado(deslocamentos) for t, cabeca, _a, _f in self._partes])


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
