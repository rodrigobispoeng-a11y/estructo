"""MET.25h: a chapa de reforço soldada na alma do pilar, no cortante do painel (NBR 8800:2024, 5.7.7.2; D-3419) e na instabilidade da alma sob as forças das mesas
das vigas (5.7.6.4; D-3922), também com a borda na inclinação da mesa do pilar de altura variável (D-3921). Sem Qt. `v`: o `soldas_do_modelo.Verificador`."""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from estructo.aco import cordoes as cd
from estructo.aco import forcas_localizadas as fl
from estructo.aco.barras import Passo
from estructo.aplicacoes import soldas_do_modelo as sm

CHAPA = "chapa de reforço"
UM_LADO = "só há de um lado da alma"
CURTA = "não passa 150 mm das mesas das vigas, em cima e embaixo"
SOLTA = "não está soldada nas duas mesas do pilar (no perfil laminado, afaste-a da alma o raio do canto; no de altura variável, corte a borda na inclinação da mesa)"
VAZADA = "tem recorte ou furo, e só a chapa cheia, de uma mesa à outra em todo o comprimento, conta"
LONGE = "está longe da alma: a norma pede o mais perto possível dela"
ALEM = 0.150                     # m: 5.7.7.2, quanto a chapa de reforço passa das forças
FOLGA = 0.001                    # m


@dataclass(frozen=True)
class Medida:
    """Uma chapa que atende à 5.7.7.2: as alturas dela em `ss`, m, a espessura, m, o aço e o que o cordão da mesa menos soldada transmite, kN/m."""
    alturas: tuple[float, ...]
    t: float
    aco: object
    solda: float


def soldadas(v, pilar):
    """As chapas soldadas no pilar, com o meio e a normal delas nos eixos dele (ao longo, nas mesas, na alma)."""
    for i in sorted(v.presas[pilar.id]):
        for c in v.prismas.get(i, ()):
            if not c.nome:
                yield c, sm.meio_da_chapa(pilar, c), np.abs(c.R[:, 0] @ pilar.R)


def _na_mesa(pilar, g, lado: int, meio: Callable[[float], float], comprimento: float, perna, eletrodo) -> float:
    """kN ao longo do pilar do cordão na mesa `lado`, só o de fora, porque entre a chapa e a alma não cabe o eletrodo; infinito na penetração total em todo o
    comprimento da chapa."""
    def fica(c) -> bool:
        s, _y, z = pilar.local((c.a + c.b) / 2)
        return abs(c.normal @ pilar.R[:, 2]) > 0.9 and lado * (float(z) - meio(float(s))) > 0 and abs((c.b - c.a) @ pilar.R[:, 0]) > 0.9 * c.comprimento
    if not (dela := [c for c in g.cordoes if fica(c)]):
        return 0.0
    longe = [abs(float(pilar.local((c.a + c.b) / 2)[1])) for c in dela]
    dela = [c for c, y in zip(dela, longe) if y > max(longe) - FOLGA]
    ao_longo = sum(abs(float((c.b - c.a) @ pilar.R[:, 0])) for c in dela)
    if perna is None:
        return math.inf if ao_longo >= 0.95 * comprimento else 0.0
    return cd.resistencia_do_metal_da_solda(cd.Grupo(dela, g.da_chapa), perna, eletrodo) * ao_longo / sum(c.comprimento for c in dela)


def medir(v, pilar, c, ss: list[float]) -> Medida:
    """A chapa `c`, paralela à alma, para as forças nas alturas `ss` do pilar; `cd.SemConta` com o motivo se ela não atende à 5.7.7.2."""
    from shapely.geometry import Polygon
    p = pilar.local(np.concatenate(c.faces[:2]))
    s0, s1 = float(p[:, 0].min()), float(p[:, 0].max())
    pe, topo = v.extremos(pilar)                     # ali não há como passar 150 mm
    # na ponta de corte inclinado, a chapa reta vai até o canto mais curto, desde que passe da mesa da viga
    baixo, cima = (pilar.local(f)[:, 0] for f in pilar.faces[:2])
    pe, topo = (min(float(baixo.max()), max(ss[0], pe)) if abs(pe - pilar.s0) < FOLGA else pe), (max(float(cima.min()), min(ss[-1], topo)) if abs(topo - pilar.s1) < FOLGA else topo)
    if s0 > max(ss[0] - ALEM, pe) + FOLGA or s1 < min(ss[-1] + ALEM, topo) - FOLGA:
        raise cd.SemConta(CURTA)
    if np.abs(p[:, 1]).min() > sm.pf.perfil(pilar.nome).b / 4000:      # até o meio da aba da mesa
        raise cd.SemConta(LONGE)
    cheia = v.cheia(c)
    if cheia.area < 0.995 * Polygon(cheia).convex_hull.area:
        raise cd.SemConta(VAZADA)
    # as duas bordas, retas na inclinação de cada mesa
    meio = (s0 + s1) / 2
    (a0, a1), (b0, b1) = sm.alturas(pilar, pilar.s0), sm.alturas(pilar, pilar.s1)
    tg0, tg1 = (b0 - a0) / (pilar.s1 - pilar.s0), (b1 - a1) / (pilar.s1 - pilar.s0)
    baixo, cima = float((p[:, 2] - tg0 * (p[:, 0] - meio)).min()), float((p[:, 2] - tg1 * (p[:, 0] - meio)).max())
    fluxo = {1: 0.0, -1: 0.0}                        # kN/m em cada mesa
    for grupos, perna, eletrodo in v.cordoes_no(pilar, c):
        for lado in fluxo:
            fluxo[lado] += min(_na_mesa(pilar, g, lado, lambda s: (baixo + cima + (tg0 + tg1) * (s - meio)) / 2, s1 - s0, perna, eletrodo) for g in grupos) / (s1 - s0)
    if not min(fluxo.values()):
        raise cd.SemConta(SOLTA)
    if cheia.area < 0.995 * (s1 - s0) * (cima - baixo):
        raise cd.SemConta(VAZADA)
    return Medida(tuple(cima - baixo + (tg1 - tg0) * (min(max(s, s0), s1) - meio) for s in ss), c.s1 - c.s0, v.aco(c), min(fluxo.values()))


def dos_dois_lados(nome: str, achados: list[tuple[bool, fl.Reforco]]) -> fl.Reforco | None:
    """O reforço dos dois lados da alma, que levam o mesmo: duas vezes o mais fraco. None sem nenhum."""
    if not achados:
        return None
    fraco = min(([r for x, r in achados if x is lado] for lado in (True, False)), key=lambda x: sum(r.vrd for r in x))
    if vrd := 2 * sum(r.vrd for r in fraco):
        return fl.Reforco(nome, vrd, passos=tuple(p for r in fraco for p in r.passos))
    return fl.Reforco(nome, motivo=next((r.motivo for _x, r in achados if r.motivo), UM_LADO))


def na_instabilidade(v, pilar, s: float, ln: float, vigas: set[tuple]) -> fl.Reforco | None:
    """5.7.6.4: o que as chapas de reforço somam à alma sob o par de forças que empurra as duas mesas na altura `s`; `ln`: a espessura da mesa da viga, m;
    `vigas`: as pontas delas, entre cujas mesas a chapa tem de ir. None se não há chapa ali."""
    perfil, achados = v.secao(pilar, s), []
    painel = [s, *(m.s for m in v.mesas(pilar, sorted(vigas), 0.70))]
    ponta = v.ate_a_ponta(pilar, s, perfil, ln)
    for c, (_s, y, _z), n in soldadas(v, pilar):
        ao_longo = pilar.local(np.concatenate(c.faces[:2]))[:, 0]
        if n[1] < 0.95 or not ao_longo.min() < s < ao_longo.max() or not sm.entre_as_mesas(pilar, c):
            continue
        try:
            m = medir(v, pilar, c, [min(painel), s, max(painel)])
            # a força se espalha na mesa do pilar; sem o raio, que fica para dentro da chapa. O mesmo cordão pode levar o cortante do painel
            faixa = (5.0 if ponta > perfil.h else 2.5) * perfil.tf + ln
            rd, passos = fl.chapa_na_instabilidade(m.alturas[1], m.t, m.aco, faixa, m.solda / math.sqrt(2), ponta < perfil.h / 2)
            achados.append((bool(y > 0), fl.Reforco(CHAPA, rd, passos=passos)))
        except cd.SemConta as motivo:
            achados.append((bool(y > 0), fl.Reforco(CHAPA, motivo=str(motivo))))
    return dos_dois_lados(CHAPA, achados)


def no_cortante(m: Medida, com_a_forca: bool) -> tuple[float, tuple[Passo, ...]]:
    """5.7.7.2: o cortante da chapa, com a menor das resistências entre as alturas dela no painel. `com_a_forca`: ela também recebe a força das mesas, e o cordão se
    divide entre os dois esforços."""
    solda = m.solda / math.sqrt(2) if com_a_forca else m.solda
    return min((fl.chapa_de_reforco(h, m.t, m.aco, solda) for h in m.alturas), key=lambda x: x[0])
