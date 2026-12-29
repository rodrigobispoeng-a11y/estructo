"""MET.38f3: as soldas da chapa que chega inclinada, em bisel, e também se prende por outra borda, como a diagonal da alma do joelho (D-4353). Sem Qt.

O par diagonal–pilar leva duas soldas: a de penetração total, nas pontas, onde o ângulo é fechado demais para o filete, e os filetes ao longo da alma."""
from __future__ import annotations

import numpy as np

from estructo.aco import cordoes as cd
from estructo.aco import ponta_inclinada as pi
from estructo.aco.materiais import GAMA_A1
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

NO_QUADRO = "a força da diagonal se confere na alma do pilar, no quadro dos nós"
INCLINADA = (0.20, 0.95)                             # cosseno entre a normal da chapa e a altura do pilar


def tem_as_duas(edificio, a: str, b: str) -> bool:
    """Se o par de peças leva uma solda de penetração total e outra que não é."""
    return len({x.tipo == ps.TOTAL for x in edificio.soldas_metalicas for y in x.secundarias if (x.principal, y) in ((a, b), (b, a))}) > 1


def contato(edificio, s: ps.SoldaMetalica, a, b):
    """`Verificador._contato` só com o que é da solda `s`: com as duas no par, a penetração total fica nas pontas inclinadas da chapa, também na que ficou no esquadro,
    e a outra, nos contatos que não são paralelos às faces em que elas chegam."""
    from estructo.aplicacoes.soldas_do_modelo import Verificador
    if tem_as_duas(edificio, a.id, b.id) and (quinas := pi.regioes(a, b)):
        rs = quinas if s.tipo == ps.TOTAL else [r for r in cd.regioes(a, b) if all(abs(float(r.normal @ q.quina.m)) < 0.7 for q in quinas if q.quina is not None)]
        return (rs, a, b) if rs else None
    return Verificador._contato(a, b)  # noqa: SLF001


def e_diagonal(pilar, chapa) -> bool:
    if not pilar.nome or chapa.nome or pf.perfil(pilar.nome).forma not in ("I", "U"):
        return False
    from estructo.aplicacoes import soldas_do_modelo as sm
    n = np.abs(chapa.R[:, 0] @ pilar.R)
    return bool(n[1] < 0.05 and INCLINADA[0] < n[0] <= INCLINADA[1] and sm.entre_as_mesas(pilar, chapa))


def da_solda(v, a, b) -> bool:
    """Se a solda entre `a` e `b` é de uma diagonal com as pontas em penetração total: a força dela sai do painel da alma, e não daqui."""
    for chapa in (x for x in (a, b) if not x.nome):
        for i in v.juntas[chapa.id]:
            for pilar in v.prismas.get(i, ()):
                if e_diagonal(pilar, chapa) and all(pontas(v, pilar, chapa)) and v._so_no_pilar(pilar, chapa):  # noqa: SLF001
                    return True
    return False


def pontas(v, pilar, chapa) -> tuple[float, float]:
    """kN, o que a penetração total de cada ponta inclinada da chapa leva: a seção que chega ali, com os cantos já cortados (Tabela 9: o metal-base), 0 na ponta sem ela."""
    ao_longo = np.cross(chapa.R[:, 0], pilar.R[:, 1])
    meio, saida = np.concatenate(chapa.faces[:2]).mean(0), [0.0, 0.0]
    for s in v.e.soldas_metalicas:
        if s.tipo != ps.TOTAL or chapa.id not in s.ids:
            continue
        for i in s.secundarias:
            if chapa.id not in (s.principal, i):
                continue
            for _u, a, b, rs, feito in v.das_soldas[(s.id, i)]:
                if isinstance(feito, str) or rs[0].quina is None or not (a.id == chapa.id or b.id == chapa.id):
                    continue
                fy = min(v.aco(a).fy, v.aco(b).fy)
                for k in (r.quina for r in rs if r.quina is not None):
                    lado = int(float((k.trechos[0][0] - meio) @ ao_longo) > 0)
                    toca = min(sum(float(np.linalg.norm(q - p)) for p, q in k.trechos), _largura(chapa, ao_longo if lado else -ao_longo))
                    saida[lado] += toca * (chapa.s1 - chapa.s0) * fy / GAMA_A1 * 1000.0
    return saida[0], saida[1]


def _largura(chapa, para: np.ndarray) -> float:
    """m, da borda da chapa na ponta do lado `para`, no meio da espessura: com o canto chanfrado ao lado do bisel, as duas faces têm larguras diferentes."""
    larguras = []
    for face in chapa.faces[:2]:
        pontos = face @ para
        larguras.append(float(np.ptp((face @ np.cross(chapa.R[:, 0], para))[pontos > pontos.max() - 1e-4])))
    return sum(larguras) / 2
