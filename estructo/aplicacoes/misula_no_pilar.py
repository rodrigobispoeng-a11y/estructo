"""MET.25i: a mísula de chapas soldadas na força das mesas da viga no pilar (D-3925). Sem Qt. `v`: o `soldas_do_modelo.Verificador`.

A mesa da mísula e a mesa oposta, as duas de fora, levam o binário inteiro, M/d mais meia normal. A mesa da viga que ficou no meio leva o que a seção
plana dá a ela, σ·A com a viga e a mísula juntas. A soma passa do equilíbrio, a favor da segurança."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import perfis_metalicos as pf

PERTO = 0.10                     # m: da face do pilar, onde ainda cabe a chapa de ligação entre ele e a mísula
ENCOSTA = 0.005                  # m
INCLINADA = 0.71                 # seno: até 45° do eixo da viga a chapa é a mesa da mísula
ALMA_INTEIRA = 0.80              # a alma da mísula tem de ir, nesta parte ao menos, de uma mesa à outra


@dataclass(frozen=True)
class Misula:
    """Junto do pilar, com as alturas a partir do meio da seção da viga, para cima dela."""
    qual: int                    # 1 em cima da viga, −1 embaixo
    y: float                     # m, o meio da mesa
    b: float                     # m
    tf: float
    tw: float
    s: float                     # m, a altura da mesa no pilar
    centrada: bool
    soldada: bool                # a mesa direto no pilar
    alma: str                    # ids
    mesa: str


def _chapas(v, ids) -> list:
    return [c for i in sorted(ids) for c in v.prismas.get(i, ()) if not c.nome]


def _no_pilar(pilar, m, c) -> np.ndarray:
    """Os cantos do plano do meio da chapa, nos eixos do pilar."""
    return pilar.local((c.faces[0] + c.faces[1]) / 2)


def _face(pilar, m) -> float:
    return max(m.lado * x for x in sm.alturas(pilar, m.s))


def em_pe(v, pilar, m) -> list:
    """As chapas soldadas na viga, no plano da alma dela, que passam da mesa `m` para fora e chegam perto do pilar: a alma da mísula, a chapa de canto, a nervura."""
    fora = m.qual * (1 if m.prisma.R[:, 2] @ pilar.R[:, 0] > 0 else -1)
    saida = []
    for c in _chapas(v, v.presas[m.no[0]]):
        if abs(c.R[:, 0] @ pilar.R[:, 1]) > 0.95:
            p = pilar.local(np.concatenate(c.faces[:2]))
            if (fora * (p[:, 0] - m.s)).max() > sm.JUNTO_DA_MESA and (m.lado * p[:, 2]).min() < _face(pilar, m) + PERTO:
                saida.append(c)
    return saida


def _ate_a_ligacao(v, pilar, m, c, ids) -> bool:
    """Se a chapa chega a uma das chapas de ligação `ids`, paralelas à mesa do pilar."""
    perto = (m.lado * pilar.local(np.concatenate(c.faces[:2]))[:, 2]).min()
    return any(perto < (m.lado * pilar.local(np.concatenate(q.faces[:2]))[:, 2]).max() + ENCOSTA for q in _chapas(v, ids) if abs(q.R[:, 0] @ pilar.R[:, 2]) > 0.94)


def _presa(v, pilar, m, c, alma: str) -> bool:
    """Se a chapa está soldada no pilar ou na mesma chapa de ligação em que a viga está, e chega até ela. A mesa inclinada cortada no esquadro só a toca numa quina: a solda
    lançada entre as duas conta."""
    com = {i for s in v.e.soldas_metalicas for i in (s.secundarias if s.principal == c.id else (s.principal,) if c.id in s.secundarias else ())}
    if pilar.id in com:
        return (m.lado * pilar.local(np.concatenate(c.faces[:2]))[:, 2]).min() < _face(pilar, m) + ENCOSTA
    return _ate_a_ligacao(v, pilar, m, c, (com & v.juntas[m.prisma.id]) - {alma})


def _misula(v, pilar, m, alma) -> Misula | None:
    """A que tem a chapa `alma`, na mesa `m` da viga; None se falta a mesa dela ou a solda no pilar."""
    viga, dela = m.prisma, pf.perfil(m.prisma.nome)
    R, na_viga = viga.R[:, 2], m.qual * abs(1 / m.parte_m) / 2
    if not _presa(v, pilar, m, alma, alma.id):
        return None
    for c in _chapas(v, v.juntas[alma.id]):
        if abs(c.R[:, 0] @ viga.R[:, 1]) > 0.05 or abs(c.R[:, 0] @ viga.R[:, 0]) > INCLINADA or not _presa(v, pilar, m, c, alma.id):
            continue
        p = _no_pilar(pilar, m, c)
        perto = (m.lado * p[:, 2]).min()
        canto = p[m.lado * p[:, 2] < perto + 0.001]
        ali = np.array([canto[:, 0].mean(), (canto[:, 1].min() + canto[:, 1].max()) / 2, canto[:, 2].mean()])
        y = float((pilar.origem + pilar.R @ ali - m.centro) @ R)
        vao = m.qual * (y - na_viga)
        na_alma = m.qual * ((np.concatenate(alma.faces[:2]) - m.centro) @ R - na_viga)
        coberto = min(na_alma.max(), vao) - max(na_alma.min(), 0.0)
        if perto > _face(pilar, m) + PERTO or vao < dela.tf / 1000 or coberto < ALMA_INTEIRA * vao - (c.s1 - c.s0):
            continue
        perto_do_pilar = (m.lado * pilar.local(np.concatenate(c.faces[:2]))[:, 2]).min() < _face(pilar, m) + ENCOSTA
        centrada = m.centrada and abs(ali[1]) <= sm.CENTRADA and abs(sm.meio_da_chapa(pilar, alma)[1]) <= sm.CENTRADA
        return Misula(m.qual, y, float(np.ptp(canto[:, 1])), c.s1 - c.s0, alma.s1 - alma.s0, float(ali[0]), centrada, perto_do_pilar, alma.id, c.id)
    return None


def misulas(v, pilar, duas) -> list[Misula]:
    """A de cada mesa da viga que tem uma. `duas`: as mesas da viga sem elas."""
    return [x for m in duas if (x := next((x for c in em_pe(v, pilar, m) if (x := _misula(v, pilar, m, c)) is not None), None)) is not None]


def com_misulas(v, pilar, duas) -> list:
    """As mesas que chegam ao pilar: as `duas` da viga e as das mísulas dela, cada uma com a parte dela na normal e no momento."""
    if not (achadas := misulas(v, pilar, duas)):
        return duas
    viga, p = duas[0].prisma, pf.perfil(duas[0].prisma.nome)
    R, meio, d = viga.R[:, 2], duas[0].centro, abs(1 / duas[0].parte_m)
    todas = [(m, m.qual * d / 2, m.b * m.tf) for m in duas]
    livre = d - p.tf / 1000
    partes = [(a, y, a * m.tf ** 2 / 12) for m, y, a in todas] + [(livre * p.tw / 1000, 0.0, p.tw / 1000 * livre ** 3 / 12)]          # área, altura, inércia própria
    for x in achadas:
        m = next(m for m in duas if m.qual == x.qual)
        todas.append((replace(m, s=x.s, tf=x.tf, b=x.b, centrada=x.centrada, soldada=x.soldada, da_misula=True), x.y, x.b * x.tf))
        alma = abs(x.y) - d / 2 - p.tf / 2000 - x.tf / 2
        partes += [(x.b * x.tf, x.y, x.b * x.tf ** 3 / 12), (alma * x.tw, x.qual * (d / 2 + p.tf / 2000 + alma / 2), x.tw * alma ** 3 / 12)]
    area = sum(a for a, _y, _i in partes)
    cg = sum(a * y for a, y, _i in partes) / area
    inercia = sum(i + a * (y - cg) ** 2 for a, y, i in partes)
    cima, baixo = max(y for _m, y, _a in todas), min(y for _m, y, _a in todas)
    saida = []
    for m, y, a in todas:
        if y in (cima, baixo):
            saida.append(replace(m, centro=meio + (cima + baixo) / 2 * R, parte_n=0.5, parte_m=(1 if y == cima else -1) / (cima - baixo)))
        else:
            saida.append(replace(m, centro=meio + cg * R, parte_n=a / area, parte_m=a * (y - cg) / inercia))
    return saida


def sem_conta(v, pilar, m) -> bool:
    """Se há junto da mesa `m`, da viga, uma chapa em pé que não faz parte de uma mísula inteira: a força chega também por ela, e não se sabe quanto.
    A que não encosta no pilar nem na chapa de ligação da viga, como a de um suporte, não leva nada a ele."""
    if m.da_misula:
        return False
    duas = v.mesas(pilar, [m.no], 0.0, com_misula=False)
    da_viga = [x for x in duas if x.qual == m.qual]
    inteiras = {x.alma for x in misulas(v, pilar, duas)}
    return any(c.id not in inteiras and ((x.lado * pilar.local(np.concatenate(c.faces[:2]))[:, 2]).min() < _face(pilar, x) + ENCOSTA or
                                         _ate_a_ligacao(v, pilar, x, c, v.juntas[x.no[0]] - {c.id})) for x in da_viga for c in em_pe(v, pilar, x))
