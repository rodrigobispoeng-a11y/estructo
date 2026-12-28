"""Barras em perfil de aço no pórtico e na grelha (MET.20b2, D-3072). Sem Qt.

A barra leva o E e o G do aço e as propriedades da seção do catálogo, sem as reduções de rigidez do concreto: nem fissuração,
nem divisor de torção, nem mesa da laje, nem os trechos rígido e flexível das ligações de concreto. O eixo passa pelo centro da
caixa do perfil. Os esforços saem daqui; a verificação do perfil é da MET.21.
"""
from __future__ import annotations

import math

from estructo.aco import materiais as aco
from estructo.aco.secoes import na_altura as secao_na_altura
from estructo.aco.secoes import secao as secao_de_aco
from estructo.analitico import contrato as ct
from estructo.modelo import cabos

FORMA = "Perfil de aço"
MATERIAL = "ACO"
SEM_REDUCAO = tuple((c, (1.0, 1.0, 1.0, 1.0)) for c in ("ELS", "ELU_horizontal", "ELU_vertical"))
DOIS_PERFIS = tuple((c, (2.0, 2.0, 2.0, 2.0)) for c, _f in SEM_REDUCAO)   # D-3320: no transpasse da terça contínua
MEIA_AREA = tuple((c, (0.5, 1.0, 1.0, 1.0)) for c, _f in SEM_REDUCAO)     # D-3077: no X só à tração as duas metades valem uma diagonal


def material() -> ct.MaterialAnalitico:
    return ct.MaterialAnalitico(MATERIAL, 0.0, "E e G do aço, NBR 8800:2024, item 4.6.2.9", e_proprio=aco.E, g_proprio=aco.G)


def perfil_do_pilar(pilar, pavimento_id: str) -> str:
    lance = pilar.lance(pavimento_id)
    return lance.perfil if lance is not None else ""


def de_aco(pilar) -> bool:
    return pilar is not None and any(lc.perfil for lc in pilar.lances)


def secao(nome: str, t: float | None = None) -> ct.SecaoAnalitica:
    """O y local é o x da seção (largura) e o z local, o y dela (altura). `t`: a fração da barra, na altura variável (AS.4b)."""
    s = secao_de_aco(nome) if t is None else secao_na_altura(nome, t)
    ang = 0.0
    if s.ixy:
        ang = math.copysign(math.pi / 4, -s.ixy) if abs(s.ix - s.iy) <= 1e-12 * (s.ix + s.iy) else \
            0.5 * math.atan(-2.0 * s.ixy / (s.ix - s.iy))
    return ct.SecaoAnalitica(ct.id_curto("S", "perfil", nome, *(() if t is None else (t,))), FORMA, s.area, s.ix, s.iy, s.ixy, ang, s.j, False,
                             (("b", ct.arred(s.b)), ("h", ct.arred(s.h))), "catalogo_" + nome)


def perfis_juntos(nomes) -> tuple:
    """Modificadores da barra com a seção do primeiro perfil em que trabalham todos os de `nomes` (D-3320 e D-3323)."""
    if len(set(nomes)) == 1:
        return SEM_REDUCAO if len(nomes) == 1 else DOIS_PERFIS
    todos = [secao_de_aco(n) for n in nomes]
    fatores = tuple(sum(getattr(s, c) for s in todos) / getattr(todos[0], c) for c in ("area", "ix", "iy", "j"))
    return tuple((c, fatores) for c, _f in SEM_REDUCAO)


def altura_do_centroide(nome: str) -> float:
    """m, do topo da caixa ao centroide."""
    s = secao_de_aco(nome)
    return s.h - s.yg


def mola_do_pilar(nome: str, angulo: float, soma: float, abaixo: float, divisor: float, texto: str, *, com_z: bool = True) -> ct.MolaLigacao:
    """A mola do pilar inteiro na grelha: giros 4·E·I·Σ(1/L)/divisor nos eixos globais e E·A/L em Z, com a inércia do perfil."""
    s = secao_de_aco(nome)
    c, s_ = math.cos(angulo), math.sin(angulo)
    # ∫y² e ∫x² globais, com x = u·c − v·s e y = u·s + v·c (u na largura, v na altura do perfil)
    em_x = s.ix * c * c + s.iy * s_ * s_ + 2.0 * s.ixy * s_ * c
    em_y = s.iy * c * c + s.ix * s_ * s_ - 2.0 * s.ixy * s_ * c
    cruzado = (s.iy - s.ix) * s_ * c + s.ixy * (c * c - s_ * s_)
    k = 4.0 * soma / divisor
    coef = [("RX", "RX", k * em_x), ("RY", "RY", k * em_y), ("RX", "RY", -k * cruzado)]
    if com_z:
        coef.append(("UZ", "UZ", s.area / abaixo))
    return ct.MolaLigacao(texto, 1.0, divisor, True, None,
                          tuple((a, b, float(x)) for a, b, x in coef if abs(x) > 1e-15 or a == b), MATERIAL)


def peso_do_lance(prisma, gama: float) -> tuple[float, float]:
    """(peso específico, volume) do prisma de `solidos_do_pilar`: no perfil, 77 kN/m³ e a área do catálogo."""
    nome = getattr(prisma, "perfil", "")
    if not nome:
        return gama, prisma.volume
    return aco.PESO_ESPECIFICO, secao_de_aco(nome).area * (prisma.z1 - prisma.z0)


def peso_por_metro(nome: str) -> float:
    from estructo.modelo import perfis_metalicos as pf
    if pf.do_cabo(nome):                                     # MET.39c: a área da seção é a equivalente, que dá a rigidez dele
        return pf.perfil(nome).massa * cabos.GRAVIDADE / 1000
    return aco.PESO_ESPECIFICO * secao_de_aco(nome).area
