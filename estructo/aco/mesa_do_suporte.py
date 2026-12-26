"""MET.9o: a mesa ou a parede de quem recebe a chapa do suporte da terça, sob o momento e a força dela (D-3328). Sem Qt.

A chapa e as nervuras são rígidas e a mesa se dobra em volta delas, ou gira com a chapa no plano dela (D-3776). Os termos vêm do trabalho em charneiras plásticas (a placa da mesa) somado ao escoamento
da alma embaixo da chapa, com o mesmo espraiamento da NBR 8800, 5.7.3. A soma foi conferida com a casca elastoplástica do `mef`, em viga I, U e tubo.

Medidas em m, forças em kN, tensões em MPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.aco.barras import KN
from estructo.aco.materiais import GAMA_A1
from estructo.modelo import perfis_metalicos as pf

ESPRAIA = 5.0                              # vezes a espessura da mesa, nos dois sentidos (NBR 8800, 5.7.3)
ENCOSTA = 2.5                              # vezes a espessura: a chapa a esta distância da alma já entrega nela


@dataclass(frozen=True)
class Apoio:
    """A face que recebe a chapa, com as almas que a seguram, medidas do meio da face."""
    largura: float
    espessura: float
    alma: float                             # espessura de cada uma
    almas: tuple[float, ...]
    fy: float


def do_perfil(nome: str, angulo: float, fy: float) -> Apoio | None:
    """None quando a face de cima não é plana ou não se conhece (tubo redondo, perfil girado, U com a alma embaixo)."""
    p = pf.perfil(nome)
    seno = abs(math.sin(angulo))
    b, h, tw, tf = p.b / 1000, p.h / 1000, p.tw / 1000, p.tf / 1000
    if p.forma == "I" and seno < 0.1:
        return Apoio(b, tf, tw, (0.0,), fy)
    if p.forma == "TR" and (seno < 0.1 or seno > 0.99):
        face = b if seno < 0.1 else h
        return Apoio(face, tw, tw, (-(face - tw) / 2, (face - tw) / 2), fy)
    if p.forma in ("U", "Ue") and seno < 0.1:
        return Apoio(b, tf, tw, (-(b - tw) / 2,), fy)
    if p.forma in ("U", "Ue") and math.sin(angulo) < -0.99:         # deitado com a alma em cima, segura pelas duas mesas
        return Apoio(h, tw, tf, (-(h - tf) / 2, (h - tf) / 2), fy)
    return None


def resistencias(a: Apoio, largura: float, frente: float, nervuras: tuple[float, ...] = (), comprimento: float = 0.0,
                 na_ponta: bool = False) -> tuple[float, float]:
    """Mrd (kN·m), no sentido da viga, e Nrd (kN). `largura`: da chapa sobre a face; `frente`: a espessura dela com os filetes; `nervuras`: a posição de cada
    uma na largura; `comprimento`: o delas, ao longo da viga."""
    mp, alma = a.espessura ** 2 / 4 * a.fy * KN, a.alma * a.fy * KN                      # kN·m/m e kN/m
    diretas = [y for y in a.almas if abs(y) - largura / 2 <= ENCOSTA * a.espessura]            # a chapa entrega direto nelas
    # a faixa dobra na frente e atrás da chapa, fora do que já se conta na alma
    m, n = 2 * mp * max(0.0, largura - len(diretas) * ESPRAIA * a.espessura), 0.0
    for y in a.almas:
        if y in diretas:
            direto = frente + ESPRAIA * a.espessura + (comprimento if any(abs(x - y) < 1e-6 for x in nervuras) else 0.0)
            m += alma * direto ** 2 / 4
            n += alma * (frente + ESPRAIA * a.espessura)
        else:                                                       # duas charneiras entre a chapa e a alma, com as pontas a 45°
            longe = abs(y) - largura / 2
            n += 2 * mp * (frente + 2 * longe) / longe
        for x in nervuras:
            if (e := abs(x - y)) > 1e-6:                            # a mesa dobra ao longo da alma, com a flecha que cresce até o fim da nervura
                m += mp * (comprimento ** 2 / (2 * e) + comprimento)
    metade = 0.5 if na_ponta else 1.0
    return m * metade / GAMA_A1, n * metade / GAMA_A1


def no_plano(a: Apoio, largura: float, frente: float, na_ponta: bool = False) -> float:
    """Mrd (kN·m) do momento no plano da chapa, em torno do eixo da viga (D-3776). `largura` e `frente` como em `resistencias`."""
    fy = a.fy * KN
    mp, diretas = a.espessura ** 2 / 4 * fy, [y for y in a.almas if abs(y) - largura / 2 <= ENCOSTA * a.espessura]
    direto = frente + ESPRAIA * a.espessura
    if len(a.almas) == 1:                                           # a mesa gira com a chapa, torce dos dois lados dela e dobra a alma que a segura
        torcao = 0.6 * fy * a.espessura ** 2 / 2 * (largura - a.espessura / 3)
        m = 2 * torcao + (min(a.alma, a.espessura) ** 2 / 4 * fy * direto if diretas else 0.0)
    else:                                                           # um binário: uma parede comprimida e a outra tracionada
        m = 0.0
        for y in a.almas:
            longe = abs(y) - largura / 2
            m += a.alma * fy * direto * abs(y) if y in diretas else 2 * mp * (frente + 2 * longe) / longe * largura / 2
    return m * (0.5 if na_ponta else 1.0) / GAMA_A1
