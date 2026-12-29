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
SEM_ELA = "a alma do pilar atende sem contar com a diagonal, no quadro dos nós"
NA_CALCULADORA = "a alma do pilar já foi verificada na ligação dimensionada em «Ligações do projeto»"
RECUSADA = "o quadro dos nós não conta com a diagonal: {}"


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
    return Verificador._contato(a, b)


def de_traves(pilar, chapa) -> bool:
    """Se a chapa corta a alma do perfil na diagonal: em pé nela, entre o enrijecedor deitado e o que corre ao longo do perfil."""
    n = np.abs(chapa.R[:, 0] @ pilar.R)
    return bool(n[1] < 0.05 and 0.20 < n[0] <= 0.95)


def a_diagonal(v, a, b):
    """Das duas chapas ou peças de uma solda, a que é uma diagonal entre as mesas de um I ou U com penetração total em alguma ponta; None se nenhuma é."""
    from estructo.aplicacoes import soldas_do_modelo as sm
    for chapa in (x for x in (a, b) if not x.nome):
        for i in sorted(v.juntas[chapa.id]):
            if any(p.nome and pf.perfil(p.nome).forma in ("I", "U") and de_traves(p, chapa) and sm.entre_as_mesas(p, chapa) and any(pontas(v, p, chapa))
                   for p in v.prismas.get(i, ())):
                return chapa
    return None


def da_solda(v, a, b) -> tuple[str, str] | None:
    """(situação, motivo) da solda entre `a` e `b` se uma delas é uma diagonal que o quadro dos nós viu. O quadro lê as soldas dos enrijecedores: só a diagonal o consulta."""
    from estructo.aplicacoes import alma_do_pilar as ap
    chapa = a_diagonal(v, a, b)
    return None if chapa is None else ap.das_diagonais(v).get(chapa.id)


def pontas(v, pilar, chapa) -> tuple[float, float]:
    """kN, o que a penetração total de cada ponta inclinada da chapa leva: a seção que chega ali, com os cantos já cortados (6.2.5: o metal-base), 0 na ponta sem ela."""
    ao_longo = np.cross(chapa.R[:, 0], pilar.R[:, 1])
    meio, toca, fy = np.concatenate(chapa.faces[:2]).mean(0), [0.0, 0.0], [v.aco(chapa).fy] * 2
    for s in v.e.soldas_metalicas:
        if s.tipo != ps.TOTAL or chapa.id not in s.ids:
            continue
        for i in s.secundarias:
            if chapa.id not in (s.principal, i):
                continue
            for _u, a, b, rs, feito in v.das_soldas[(s.id, i)]:
                if isinstance(feito, str):
                    continue
                for k in (r.quina for r in rs if r.quina is not None):
                    lado = int(float((k.trechos[0][0] - meio) @ ao_longo) > 0)
                    toca[lado] += sum(float(np.linalg.norm(q - p)) for p, q in k.trechos)
                    fy[lado] = min(fy[lado], v.aco(a).fy, v.aco(b).fy)
    # duas soldas na mesma ponta não passam da seção da chapa
    return tuple(min(toca[k], _largura(chapa, ao_longo * (1 if k else -1))) * (chapa.s1 - chapa.s0) * fy[k] / GAMA_A1 * 1000.0 for k in (0, 1))


def _largura(chapa, para: np.ndarray) -> float:
    """m, da borda da chapa na ponta do lado `para`, no meio da espessura: com o canto chanfrado ao lado do bisel, as duas faces têm larguras diferentes."""
    larguras = []
    for face in chapa.faces[:2]:
        pontos = face @ para
        larguras.append(float(np.ptp((face @ np.cross(chapa.R[:, 0], para))[pontos > pontos.max() - 1e-4])))
    return sum(larguras) / 2
