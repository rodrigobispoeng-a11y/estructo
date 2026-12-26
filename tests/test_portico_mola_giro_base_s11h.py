"""S.11h (Eng. Rodrigo, 30/11/2026): mola de giro na base do pilar no pórtico (RX e RY), como os «coeficientes de mola»
da base do TQS (no .POR do Mod-Padrão, os pilares das fachadas têm RX e RY em mola, «E» nas RESTRICOES).

Oráculo à mão: pilar isolado em balanço, de 0 a 3,00 m, base sem translação (mola horizontal 0 = restrita), força
H = 10 kN no topo em X. A mola de giro k só acrescenta o giro de corpo rígido da base: θ = M/k = H·L/k, e o topo anda
Δu = θ·L = H·L²/k a mais que com a base engastada. Com k = 900 kN·m/rad: Δu = 10 · 9 / 900 = 0,100 m. O momento na base
não muda (isostático): H·L = 30 kN·m.
"""
from dataclasses import replace

import pytest

from estructo.analitico import contrato as ct
from estructo.analitico import portico
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

H, L, K = 10.0, 3.0, 900.0


def _modelo(mola=None, criterio=None, articulada=False):
    ed = Edificio("S11h", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, L, "Fundação"),
                                                     Pavimento("Cobertura", L, L, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", id="P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id,
                 mola_base_rotacao=mola, base_articulada_portico=articulada, mola_base_horizontal=0.0)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.30, 0.30
    ed.pilares.append(p)
    if criterio is not None:
        proj.criterios.append(Criterio("portico_mola_base_rotacao", criterio, "edifício", ed.id))
    return proj, ed


def _topo_e_base(proj, ed):
    s = portico.gerar(proj, ed)
    topo = max(s.nos, key=lambda n: n.z).id
    snap = replace(s, casos=(ct.CasoAnalise("H", "ELU_horizontal"),),
                   cargas_nodais=(ct.CargaNodal("FH", "H", topo, (H, 0.0, 0.0), (0.0, 0.0, 0.0),
                                                (ct.OrigemAnalitica("T", 1, "carga", None, 0, 1, "teste"),)),))
    r = ss.resolver_snapshot(ct.com_hash(snap), "H")
    (v,) = s.vinculos
    return s, v, r.deslocamentos[topo][0], r.reacoes[v.no]


def test_vinculo_com_mola_de_giro():
    s, v, _u, _r = _topo_e_base(*_modelo(mola=K))
    assert dict(v.molas)["RX"] == pytest.approx(K) and dict(v.molas)["RY"] == pytest.approx(K)
    assert not v.restricoes[3] and not v.restricoes[4]


def test_topo_anda_h_l2_sobre_k_a_mais():
    _s, _v, u0, r0 = _topo_e_base(*_modelo())
    _s, _v, u1, r1 = _topo_e_base(*_modelo(mola=K))
    assert u1 - u0 == pytest.approx(H * L ** 2 / K, rel=1e-6)
    assert H * L ** 2 / K == pytest.approx(0.100)
    assert abs(r1[4]) == pytest.approx(H * L, rel=1e-6) and abs(r0[4]) == pytest.approx(H * L, rel=1e-6)


def test_criterio_padrao_restrito_e_criterio_do_edificio():
    _s, v, _u, _r = _topo_e_base(*_modelo())
    assert "RX" not in dict(v.molas) and v.restricoes[3] and v.restricoes[4]       # padrão 0 = restrito, como o TQS
    _s, v, _u, _r = _topo_e_base(*_modelo(criterio=K))
    assert dict(v.molas)["RY"] == pytest.approx(K)


def test_articulada_vale_sobre_a_mola():
    """Só o vínculo: o balanço com a base articulada é um mecanismo."""
    (v,) = portico.gerar(*_modelo(mola=K, articulada=True)).vinculos
    assert "RX" not in dict(v.molas) and not v.restricoes[3] and not v.restricoes[4]
