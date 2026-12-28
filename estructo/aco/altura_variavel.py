"""I soldado de altura variável (AS.4b): NBR 8800:2024, Anexo G. Sem Qt.

O anexo aplica a Seção 5 com adaptações: a tração e a compressão com a seção de menor altura, os parâmetros de esbeltez da flexão com a de
maior altura e a força de flambagem no plano da alma e na torção por análise racional. Aqui ela é o menor autovalor da barra de extremos
rotulados com a rigidez variando ao longo dela (Ritz, série de senos); as escolhas estão na D-3503.

As frações `t` vão de 0, no início da barra lançada, a 1, no fim.
"""
from __future__ import annotations

import itertools
import math
from functools import lru_cache

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import torcao_das_outras_pecas as tp
from estructo.aco.materiais import GAMA_A1, Aco, E, G
from estructo.aco.secoes import SecaoAco, na_altura

TERMOS = 12                                 # senos da série: o erro na força crítica fica abaixo de 0,1 % com alturas de 1 para 5
_GAUSS = np.polynomial.legendre.leggauss(48)


def forca_critica(flexao, cortante, geometrica, comprimento: float) -> float:
    """O menor N de ∫(B·v″² + C·v′²) = N·∫ R·v′², com v = 0 e v″ = 0 nas pontas. Cada termo é uma função da fração 0 a 1 do comprimento.

    Com B = E·Ix, C = 0 e R = 1 é a flexão no plano da alma; com B = E·Cw, C = G·J e R = r0², a torção."""
    x, w = (_GAUSS[0] + 1) / 2, _GAUSS[1] / 2
    k = np.arange(1, TERMOS + 1)[:, None] * math.pi
    d1, d2 = k * np.cos(k * x), k ** 2 * np.sin(k * x)
    b, c, r = (np.array([f(t) for t in x]) * w for f in (flexao, cortante, geometrica))
    rigida = (d2 * b) @ d2.T / comprimento ** 4 + (d1 * c) @ d1.T / comprimento ** 2
    inversa = np.linalg.inv(np.linalg.cholesky((d1 * r) @ d1.T / comprimento ** 2))
    return float(np.linalg.eigvalsh(inversa @ rigida @ inversa.T)[0])


def _extremas(nome: str, t0: float, t1: float) -> tuple[SecaoAco, SecaoAco]:
    """(a de menor altura, a de maior) entre as duas frações."""
    return tuple(sorted((na_altura(nome, t0), na_altura(nome, t1)), key=lambda s: s.h))


@lru_cache(maxsize=4096)
def flambagem(nome: str, t0: float, t1: float, comprimento: float, lx: float, ly: float, lz: float = 0.0) -> tuple[tuple[str, float], ...]:
    """Ne (MN) de cada modo da peça entre as frações `t0` e `t1`, de comprimento `comprimento` (m) (G.3). O comprimento de flambagem que não é o
    da própria peça conta com a menor rigidez dela inteira."""
    menor, maior = _extremas(nome, t0, t1)

    def secao(x: float) -> SecaoAco:
        return na_altura(nome, t0 + (t1 - t0) * x)
    lz = lz or max(lx, ly)                                   # como nas prismáticas
    nex = forca_critica(lambda x: E * secao(x).ix, lambda x: 0.0, lambda x: 1.0, lx) if abs(lx - comprimento) < 1e-3 else \
        math.pi ** 2 * E * menor.ix / lx ** 2
    nez = forca_critica(lambda x: E * secao(x).cw, lambda x: G * secao(x).j, lambda x: secao(x).r0 ** 2, lz) if abs(lz - comprimento) < 1e-3 else \
        (math.pi ** 2 * E * menor.cw / lz ** 2 + G * menor.j) / maior.r0 ** 2
    return (("Flexão em x", nex), ("Flexão em y", math.pi ** 2 * E * menor.iy / ly ** 2), ("Torção", nez))


@lru_cache(maxsize=4096)
def compressao(nome: str, aco: Aco, t0: float, t1: float, comprimento: float, lx: float, ly: float, lz: float = 0.0) -> ba.Resistencia:
    """G.3: 5.3 com a seção de menor altura e as forças de `flambagem`."""
    menor, ne = _extremas(nome, t0, t1)[0], flambagem(nome, t0, t1, comprimento, lx, ly, lz)
    return ba._compressao(menor, aco, list(ne), [ba.Passo("L/r", esbeltez(nome, t0, t1, comprimento, lx, ly), "", "5.3.7"),  # noqa: SLF001
                                                 ba.Passo("h da seção", menor.h * 1000, "mm", "G.3")])


def esbeltez(nome: str, t0: float, t1: float, comprimento: float, lx: float, ly: float) -> float:
    """KL/r da barra prismática com a seção de menor altura e a mesma força de flambagem por flexão."""
    ne = min(v for modo, v in flambagem(nome, t0, t1, comprimento, lx, ly) if modo != "Torção")
    return math.pi * math.sqrt(E * _extremas(nome, t0, t1)[0].area / ne)


@lru_cache(maxsize=4096)
def tracao(nome: str, aco: Aco, t0: float, t1: float) -> ba.Resistencia:
    """G.2: a seção bruta de menor altura."""
    return ba.tracao(_extremas(nome, t0, t1)[0], aco)


@lru_cache(maxsize=4096)
def flexao_x(nome: str, aco: Aco, t0: float, t1: float, lb: float) -> ba.Resistencia:
    """G.4: o momento resistente da seção de maior altura do trecho de `lb` metros entre contenções, com Cb = 1. O das outras seções dele é este
    vezes `reducao_x`: a esbeltez fica a da maior, a favor da segurança."""
    maior = _extremas(nome, t0, t1)[1]
    r = ba.flexao_x(maior, aco, lb, 1.0)
    return ba.Resistencia(r.rd, r.modo, r.modos, (ba.Passo("h da seção", maior.h * 1000, "mm", "G.4.2"), *r.passos))


def reducao_x(nome: str, t0: float, t1: float, t: float) -> float:
    """Mrd da seção em `t` sobre o da maior altura do trecho: a menor das relações entre os módulos elásticos e entre os plásticos."""
    maior, aqui = _extremas(nome, t0, t1)[1], na_altura(nome, t)
    return min(aqui.wx / maior.wx, aqui.zx / maior.zx, 1.0)


@lru_cache(maxsize=4096)
def flexao_y(nome: str, aco: Aco, t0: float, t1: float) -> ba.Resistencia:
    return min((ba.flexao_y(s, aco) for s in _extremas(nome, t0, t1)), key=lambda r: r.rd)


@lru_cache(maxsize=20000)
def cortante_y(nome: str, aco: Aco, t: float) -> ba.Resistencia:
    """A alma da própria seção: com a mesma espessura, a mais alta pode resistir a menos."""
    return ba.cortante_y(na_altura(nome, t), aco)


def cortante_das_mesas(x: np.ndarray, m: np.ndarray, h: np.ndarray) -> np.ndarray:
    """kN: o que a inclinação das mesas acrescenta à alma, |M/h0|·|dh/dx|, só onde o momento cresce para o lado mais baixo. No outro sentido ela
    alivia a alma, e o alívio não se conta. `m`: combinação × estação; `h`: a altura entre os centros das mesas em cada estação (m)."""
    # as estações das pontas de barras vizinhas repetem a abscissa
    unicas, onde = np.unique(np.round(x, 9), return_inverse=True)
    if len(unicas) < 2:
        return np.zeros_like(m)
    primeira = np.array([int(np.flatnonzero(onde == k)[0]) for k in range(len(unicas))])
    dm = np.gradient(np.abs(m[:, primeira]), unicas, axis=1)[:, onde]
    dh = np.gradient(h[primeira], unicas)[onde]
    return np.where(dm * dh < 0.0, np.abs(m) / h * np.abs(dh), 0.0)


def verificar(pior, nome: str, aco: Aco, nomes: list[str], x: np.ndarray, esf: np.ndarray, *, fracao, comprimento: float, lx: float, ly: float,
              trechos, viga: bool, axial_de_viga: float, destravados=None, lz: float = 0.0, mesas=(None, None), do_portico=None) -> None:
    """As verificações da peça em `pior` (`verificacao_edificio._Pior`). `esf`: combinação × estação × (N, Vy, Vz, T, My, Mz) locais, com a tração
    positiva; `fracao(x)`: a da barra na abscissa da peça; `trechos`: entre contenções laterais (m); `destravados`: trecho → Lb (m), quando
    passa do próprio trecho (D-3509). O Cb é sempre 1. `lz` e `mesas`: o KLz e o Lb da mesa de cima e da de baixo digitados (D-4311)."""
    n, vx, vy, mx, my = -esf[..., 0], esf[..., 1], esf[..., 2], esf[..., 4], esf[..., 5]
    t0, t1 = fracao(0.0), fracao(comprimento)
    ts = [min(max(fracao(float(v)), min(t0, t1)), max(t0, t1)) for v in x]
    tol = 1e-3                                                                    # kN e kN·m
    r_c = compressao(nome, aco, t0, t1, comprimento, lx, ly, lz) if n.max() > tol else None
    r_t = tracao(nome, aco, t0, t1) if n.min() < -tol else None
    r_my = flexao_y(nome, aco, t0, t1) if np.abs(my).max() > tol else None
    tem_mx = np.abs(mx).max() > tol
    altura = np.array([na_altura(nome, t).h - na_altura(nome, t).tf for t in ts])
    total = np.abs(vy) + (cortante_das_mesas(x, mx, altura) if tem_mx else 0.0)
    if total.max() > tol:
        rds = [cortante_y(nome, aco, t) for t in ts]
        c, k = np.unravel_index((total / np.array([r.rd for r in rds])).argmax(), total.shape)
        passos = (ba.Passo("h da seção", na_altura(nome, ts[k]).h * 1000, "mm"), ba.Passo("V do pórtico", abs(float(vy[c, k])), "kN"),
                  ba.Passo("V das mesas inclinadas", float(total[c, k]) - abs(float(vy[c, k])), "kN"), *rds[k].passos)
        pior.por("Cortante na alma", total[c, k], rds[k].rd, "kN", nomes[c], rds[k].modo, float(x[k]), "5.4.3 e Anexo G", passos)
    if np.abs(vx).max() > tol:
        r = ba.cortante_x(_extremas(nome, t0, t1)[0], aco)
        c, k = np.unravel_index(np.abs(vx).argmax(), vx.shape)
        pior.por("Cortante nas mesas", abs(vx[c, k]), r.rd, "kN", nomes[c], r.modo, float(x[k]), "5.4.3", r.passos)
    axial = np.zeros_like(n)
    for parte, rd, qual, item in ((n, r_c, "Compressão", "5.3 e G.3"), (-n, r_t, "Tração", "5.2 e G.2")):
        if rd is not None:
            axial = np.maximum(axial, np.maximum(parte, 0.0) / rd.rd)
            c, k = np.unravel_index(parte.argmax(), parte.shape)
            pior.por(qual, parte[c, k], rd.rd, "kN", nomes[c], rd.modo, float(x[k]), item, rd.passos)
    if not (viga and axial.max() < axial_de_viga):
        if r_c is not None:
            pior.por("Esbeltez", esbeltez(nome, t0, t1, comprimento, lx, ly), 200.0, "", "—", "", None, "5.3.7")
        elif r_t is not None:
            pior.por("Esbeltez", comprimento / _extremas(nome, t0, t1)[0].rmin, 300.0, "", "—", "", None, "5.2.8")
    if not tem_mx and r_my is None and do_portico is None:
        return
    nex, ney = (v * 1e3 for _modo, v in flambagem(nome, t0, t1, comprimento, lx, ly)[:2])
    nc = np.maximum(n, 0.0).max(axis=1)                                           # C.2.2, com a carga no vão (Cm = 1)
    if (nc >= min(nex, ney)).any():
        c = int(nc.argmax())
        pior.por("Axial com flexão", nc[c], min(nex, ney), "kN", nomes[c], "Flambagem elástica da barra", None, "C.2.2", razao=math.inf)
        return
    b1x, b1y = (1.0 / (1.0 - nc / ne) for ne in (nex, ney))
    mxa, mya = np.abs(mx) * b1x[:, None], np.abs(my) * b1y[:, None]
    razao_x, razao_y = np.zeros_like(n), np.zeros_like(n)
    if r_my is not None:
        razao_y = mya / r_my.rd
        c, k = np.unravel_index(mya.argmax(), mya.shape)
        pior.por("Flexão no plano das mesas (My)", mya[c, k], r_my.rd, "kN·m", nomes[c], r_my.modo, float(x[k]), "5.4.2 e Anexo D", r_my.passos)
    if tem_mx:
        # com o Lb de uma mesa digitado, cada mesa só responde onde é a comprimida
        lados = ((None, None),) if mesas == (None, None) else tuple(zip((mx < 0, mx >= 0), mesas))
        for (q, (a, b)), (comprime, digitado) in itertools.product(enumerate(trechos), lados):
            dentro = np.flatnonzero((x >= a - 1e-9) & (x <= b + 1e-9))
            momento = mxa[:, dentro] if comprime is None else np.where(comprime, mxa, 0.0)[:, dentro]
            if not len(dentro) or momento.max() <= tol:
                continue
            ta, tb = fracao(a), fracao(b)
            r = flexao_x(nome, aco, ta, tb, round(max(b - a, (destravados or {}).get(q, 0.0)) if digitado is None else digitado, 4))
            f = np.array([reducao_x(nome, ta, tb, ts[k]) for k in dentro])
            aqui = momento / (r.rd * f)
            razao_x[:, dentro] = np.maximum(razao_x[:, dentro], aqui)
            c, k = np.unravel_index(aqui.argmax(), aqui.shape)
            onde = int(dentro[k])
            passos = (*r.passos, ba.Passo("h onde governa", na_altura(nome, ts[onde]).h * 1000, "mm"), ba.Passo("Mrd aqui/Mrd da maior", float(f[k])))
            pior.por("Flexão no plano da alma (Mx)", mxa[c, onde], r.rd * f[k], "kN·m", nomes[c], r.modo, float(x[onde]), "5.4.2 e G.4", passos)
    momentos = razao_x + razao_y
    soma_sem_torcao = np.where(axial >= 0.2, axial + 8 / 9 * momentos, axial / 2 + momentos)            # 5.5.1.2
    if do_portico is not None:                                                    # D-4240: a seção de cada estação
        secoes = [na_altura(nome, t) for t in ts]
        sigma = np.array([min(aco.fy / GAMA_A1, ba.flexao_y(s, aco).rd / s.wy / 1e3) for s in secoes])
        teto = 1e3 * aco.fy / GAMA_A1
        elasticas = axial + np.maximum(razao_x, mxa / (np.array([s.wx for s in secoes]) * teto)) + np.maximum(razao_y, mya / (np.array([s.wy for s in secoes]) * teto))
        corte = total / np.array([cortante_y(nome, aco, t).rd for t in ts]) + np.abs(vx) / ba.cortante_x(_extremas(nome, t0, t1)[0], aco).rd
        tp.verificar(pior, "Torção com flexão", tp.Tensoes.de(secoes), aco, sigma, do_portico, nomes, x, esf[..., 3], soma_sem_torcao, elasticas, corte)
    if axial.max() > 1e-6 or tem_mx and r_my is not None:
        total = soma_sem_torcao
        c, k = np.unravel_index(total.argmax(), total.shape)
        pior.por("Axial com flexão" if axial.max() > 1e-6 else "Flexão nos dois planos", total[c, k], 1.0, "", nomes[c], "", float(x[k]), "5.5.1.2",
                 (ba.Passo("h da seção", na_altura(nome, ts[k]).h * 1000, "mm"), ba.Passo("Nsd/Nrd", float(axial[c, k])),
                  ba.Passo("Mx,sd/Mx,rd", float(razao_x[c, k])), ba.Passo("My,sd/My,rd", float(razao_y[c, k])),
                  ba.Passo("B1x", float(b1x[c]), "", "C.2.2"), ba.Passo("B1y", float(b1y[c]), "", "C.2.2")))
