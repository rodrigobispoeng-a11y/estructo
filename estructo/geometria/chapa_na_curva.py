"""MET.25u: a chapa que se solda na parede do tubo redondo, com a borda recortada na curva dele (a da mesa da viga, de través) ou reta (a da alma, em pé). Sem Qt.

A solda se mede no plano que tangencia o tubo no meio da chapa, com a borda dela reta, como na ponta da viga (D-4008); no desenho, os cordões voltam à curva.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import perfis_metalicos as pf

PARTES = 16                      # facetas do arco: iguais em ângulo, para o desenho e o CNC as lerem como um arco só
NA_CURVA = 0.0005                # m, do canto da chapa à superfície do tubo
FORA_DO_MEIO = 0.25              # do raio: a chapa em pé mais afastada que isto do eixo do tubo não encosta de frente
MENOR_BORDA = 0.02               # m


def borda(centro, raio: float, y0: float, y1: float) -> np.ndarray:
    """Os pontos (x, y) da curva do tubo, do lado de x crescente, de `y0` a `y1`. `ForaDoTubo` quando uma das pontas passa ao lado dele."""
    a, b = ((y - centro[1]) / raio for y in (y0, y1))
    if max(abs(a), abs(b)) > bl.SEM_FOLGA:
        raise bl.ForaDoTubo("a chapa passa ao lado do tubo")
    ang = np.linspace(*(math.asin(min(max(k, -1.0), 1.0)) for k in (a, b)), PARTES + 1)
    return np.column_stack([centro[0] + raio * np.cos(ang), centro[1] + raio * np.sin(ang)])


def _raio(p) -> float:
    """m; zero se a peça não é um tubo redondo."""
    return pf.perfil(p.nome).h / 2000 if p.nome and pf.perfil(p.nome).forma == "TC" else 0.0


def _no_tubo(chapa, tubo) -> np.ndarray:
    """Os cantos da chapa, no meio da espessura, nos eixos do tubo."""
    uv = np.array(chapa.secao, float)
    return tubo.local(chapa.origem + np.column_stack([np.full(len(uv), (chapa.s0 + chapa.s1) / 2), uv]) @ chapa.R.T)


def _da_curva(chapa, tubo, raio: float):
    """(direção do eixo do tubo para o meio da chapa, no plano dela, os índices dos cantos na curva) da chapa de través recortada na curva; None se não é uma."""
    q = _no_tubo(chapa, tubo)
    n = len(q)
    if abs(float(chapa.R[:, 0] @ tubo.R[:, 0])) < 0.9999 or not tubo.s0 < q[0, 0] < tubo.s1:
        return None
    nela = np.abs(np.hypot(q[:, 1], q[:, 2]) - raio) < NA_CURVA
    comeco = [k for k in range(n) if nela[k] and not nela[k - 1]]
    if len(comeco) != 1 or nela.sum() < 4:
        return None
    ks = [(comeco[0] + j) % n for j in range(int(nela.sum()))]
    corda = q[ks[-1], 1:] - q[ks[0], 1:]
    d = np.array([-corda[1], corda[0]]) / np.linalg.norm(corda)
    d = d if d @ q[ks, 1:].mean(axis=0) > 0 else -d
    fundo = float(q[ks[0], 1:] @ d)
    if fundo < -NA_CURVA or float((q[:, 1:] @ d).min()) < fundo - NA_CURVA:          # abraça mais que meio tubo, ou segue para trás dele
        return None
    return d, ks


def _em_pe(chapa, tubo, raio: float):
    """O mesmo, da chapa em pé que encosta de frente no tubo com uma borda reta."""
    q, eixo = _no_tubo(chapa, tubo), tubo.R.T @ chapa.R[:, 0]
    if abs(float(eixo[0])) > 0.02:
        return None
    d = np.array([-eixo[2], eixo[1]]) / math.hypot(eixo[1], eixo[2])
    x = q[:, 1:] @ d
    if x.mean() < 0:
        d, x = -d, -x
    ks = [k for k in range(len(q)) if x[k] < x.min() + NA_CURVA]
    if abs(float(q[0, 1:] @ [-d[1], d[0]])) > FORA_DO_MEIO * raio or abs(x.min() - raio) > pa.CONTATO or np.ptp(q[ks, 0]) < MENOR_BORDA:
        return None
    return d, ks


def _achada(chapa, tubo, de_traves: bool):
    if chapa.nome or chapa.secao1 or not (raio := _raio(tubo)):
        return None
    achada = (_da_curva if de_traves else _em_pe)(chapa, tubo, raio)
    return None if achada is None else (*achada, raio)


def sai(chapa, tubo) -> np.ndarray | None:
    """A direção, no edifício, do eixo do tubo para a chapa de través recortada na curva dele; None se não é uma."""
    achada = _achada(chapa, tubo, True)
    return None if achada is None else tubo.R[:, 1:] @ achada[0]


def quinas(chapa, tubo) -> np.ndarray:
    """As duas pontas da curva da chapa de través, no edifício."""
    _d, ks, _raio_ = _achada(chapa, tubo, True)
    return tubo.origem + _no_tubo(chapa, tubo)[[ks[0], ks[-1]]] @ tubo.R.T


def no_plano(a, b, de_traves: bool = True):
    """(a, b) com o tubo pelo plano que o tangencia e a chapa com a borda reta nele; None se não são um tubo redondo e uma chapa soldada assim."""
    for tubo, chapa in ((a, b), (b, a)):
        if (achada := _achada(chapa, tubo, de_traves)) is None:
            continue
        d, ks, raio = achada
        q = _no_tubo(chapa, tubo)[:, 1:]
        no_edificio = tubo.R[:, 1:] @ d
        na_chapa = np.array([no_edificio @ chapa.R[:, 1], no_edificio @ chapa.R[:, 2]])
        uv = np.array(chapa.secao, float)
        uv[ks] += (raio - q[ks] @ d)[:, None] * na_chapa
        fica = [k for k in range(len(uv)) if k not in ks[1:-1]] if de_traves else range(len(uv))
        reta, tangente = replace(chapa, secao=tuple(tuple(map(float, uv[k])) for k in fica)), pa.tangente(tubo, no_edificio)
        return (tangente, reta) if tubo is a else (reta, tangente)
    return None


def na_curva(chapa, tubo, linhas) -> list[tuple] | None:
    """Os cordões medidos no plano que tangencia o tubo, levados à curva dele; None se a chapa não é recortada nela."""
    if (d := sai(chapa, tubo)) is None:
        return None
    saida, de_lado = [], np.cross(tubo.R[:, 0], d)
    for p, q in linhas:
        n = PARTES if abs(float(np.subtract(q, p) @ de_lado)) > 0.01 else 1
        pontos = np.linspace(p, q, n + 1)
        w = pontos - tubo.origem
        pontos = pontos + np.outer(np.sqrt(np.maximum(_raio(tubo) ** 2 - (w @ de_lado) ** 2, 0.0)) - _raio(tubo), d)
        saida += [(tuple(x), tuple(y)) for x, y in zip(pontos[:-1].tolist(), pontos[1:].tolist())]
    return saida
