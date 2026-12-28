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


@dataclass(frozen=True)
class Apoio:
    """A face que recebe a chapa, com as almas que a seguram, medidas do meio da face."""
    largura: float
    espessura: float
    alma: float                             # espessura de cada uma
    almas: tuple[float, ...]
    fy: float
    altura: float = 0.0                     # do tubo, entre os eixos das paredes de cima e de baixo; zero nas seções abertas


def do_perfil(nome: str, angulo: float, fy: float) -> Apoio | None:
    """None quando a face de cima não é plana ou não se conhece (tubo redondo, perfil girado, U com a alma embaixo)."""
    p = pf.perfil(nome)
    seno = abs(math.sin(angulo))
    b, h, tw, tf = p.b / 1000, p.h / 1000, p.tw / 1000, p.tf / 1000
    if p.forma == "I" and seno < 0.1:
        b, tf = (x / 1000 for x in pf.mesas_do_i(p)[0 if math.cos(angulo) > 0 else 1])                # a de baixo, no perfil de cabeça para baixo
        return Apoio(b, tf, tw, (0.0,), fy)
    if p.forma == "TR" and (seno < 0.1 or seno > 0.99):
        face, outra = (b, h) if seno < 0.1 else (h, b)
        return Apoio(face, tw, tw, (-(face - tw) / 2, (face - tw) / 2), fy, outra - tw)
    if p.forma in ("U", "Ue") and seno < 0.1:
        return Apoio(b, tf, tw, (-(b - tw) / 2,), fy)
    if p.forma in ("U", "Ue") and math.sin(angulo) < -0.99:         # deitado com a alma em cima, segura pelas duas mesas
        return Apoio(h, tw, tf, (-(h - tf) / 2, (h - tf) / 2), fy)
    return None


def _na_dobra(a: Apoio, largura: float, frente: float, y: float) -> float:
    """kN que a mesa leva em flexão da borda da chapa à alma em `y`: duas charneiras, com as pontas a 45°. Infinito com a chapa sobre a alma."""
    longe = abs(y) - largura / 2
    return 2 * a.espessura ** 2 / 4 * a.fy * KN * (frente + 2 * longe) / longe if longe > 1e-6 else math.inf


def _diretas(a: Apoio, largura: float, frente: float) -> list[float]:
    """As almas em que a chapa entrega a força direto: as de baixo dela e as tão perto que a mesa entre as duas não governa."""
    return [y for y in a.almas if _na_dobra(a, largura, frente, y) >= a.alma * a.fy * KN * (frente + ESPRAIA * a.espessura)]


def separadas(a: Apoio, largura: float, frente: float, entre: float) -> bool:
    """Se duas chapas iguais, com `entre` metros de centro a centro, dobram cada uma o seu pedaço da mesa: a alma de uma, espraiada, e as charneiras a
    45° dela não chegam às da outra (D-4072)."""
    longe = [abs(y) - largura / 2 for y in a.almas if y not in _diretas(a, largura, frente)]
    return entre >= frente + max([ESPRAIA * a.espessura, *(2 * x for x in longe)]) - 1e-9


def resistencias(a: Apoio, largura: float, frente: float, nervuras: tuple[float, ...] = (), comprimento: float = 0.0,
                 na_ponta: bool = False) -> tuple[float, float]:
    """Mrd (kN·m), no sentido da viga, e Nrd (kN). `largura`: da chapa sobre a face; `frente`: a espessura dela com os filetes; `nervuras`: a posição de cada
    uma na largura; `comprimento`: o delas, ao longo da viga."""
    mp, alma = a.espessura ** 2 / 4 * a.fy * KN, a.alma * a.fy * KN                      # kN·m/m e kN/m
    diretas = _diretas(a, largura, frente)
    # a faixa dobra na frente e atrás da chapa, fora do que já se conta na alma
    m, n = 2 * mp * max(0.0, largura - len(diretas) * ESPRAIA * a.espessura), 0.0
    for y in a.almas:
        if y in diretas:
            direto = frente + ESPRAIA * a.espessura + (comprimento if any(abs(x - y) < 1e-6 for x in nervuras) else 0.0)
            m += alma * direto ** 2 / 4
            n += alma * (frente + ESPRAIA * a.espessura)
        else:
            n += _na_dobra(a, largura, frente, y)
        for x in nervuras:
            if (e := abs(x - y)) > 1e-6:                            # a mesa dobra ao longo da alma, com a flecha que cresce até o fim da nervura
                m += mp * (comprimento ** 2 / (2 * e) + comprimento)
    metade = 0.5 if na_ponta else 1.0
    return m * metade / GAMA_A1, n * metade / GAMA_A1


def no_plano(a: Apoio, largura: float, frente: float, atras: float = math.inf, adiante: float = math.inf,
             vizinhas: tuple[float, float] = (math.inf, math.inf)) -> float:
    """Mrd (kN·m) do momento no plano da chapa, em torno do eixo da viga (D-3776). `largura` e `frente` como em `resistencias`; `atras` e `adiante`: da
    chapa às pontas livres da viga; `vizinhas`: da chapa ao meio do caminho até a de trás e a da frente. A alma de lá em diante já segura a outra; o tubo
    não precisa disso (D-4074)."""
    fy = a.fy * KN
    diretas = _diretas(a, largura, frente)
    if len(a.almas) == 1:                                           # a mesa gira com a chapa, torce dos dois lados dela e dobra a alma que a segura
        dela = [max(0.0, min(x, meio)) for x, meio in zip((atras, adiante), vizinhas, strict=True)]    # a viga que segura só esta chapa
        torcao, alma = 0.6 * fy * a.espessura ** 2 / 2 * (largura - a.espessura / 3), min(a.alma, a.espessura) ** 2 / 4 * fy
        # de cada lado, a torção só vai até onde a alma que há até a ponta, ou até a metade da vizinha, a descarrega; a do lado da vizinha conta uma vez só
        embaixo = ESPRAIA / 2 * a.espessura if diretas else 0.0
        m = sum(min(min(torcao, alma * x) + alma * min(embaixo, x), alma * meio) for x, meio in zip(dela, vizinhas, strict=True))
        return (m + (alma * frente if diretas else 0.0)) / GAMA_A1
    # um binário: uma parede comprimida e a outra tracionada
    na_parede = a.alma * fy * (frente + ESPRAIA * a.espessura)
    m = sum(na_parede * abs(y) if y in diretas else _na_dobra(a, largura, frente, y) * largura / 2 for y in a.almas)
    ponta = min(atras, adiante)
    if not a.altura:
        return m * (0.5 if ponta < a.largura else 1.0) / GAMA_A1
    # o binário também tira o tubo do esquadro: os quatro cantos dobram ao longo dele e as paredes fletem no plano delas
    mp, paredes = a.espessura ** 2 / 4 * fy, (a.almas[-1] - a.almas[0]) * a.alma * a.altura ** 2 / 4 * fy
    distorce = 8 * math.sqrt(mp * paredes)
    if ponta < math.inf:
        distorce = min(distorce, 4 * mp * (ponta + math.sqrt(ponta ** 2 + paredes / (2 * mp))))
    return m / math.hypot(1.0, m / distorce) / GAMA_A1
