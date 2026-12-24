"""PG.65 (24/12/2026): na 2ª ordem dos pilares, os índices de cada um dos três pórticos saem antes do seguinte (OBRA-7:
~1 GB em cada um). Oráculo: a mesma conta com os índices guardados até o fim."""
import copy
from dataclasses import replace

import pytest
from test_andamento_global import _caso

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.aplicacoes import portico_em_etapas as pe


@pytest.fixture(scope="module")
def caso():
    proj, ed = _caso()
    return proj, ed, pm.portico_resolvido(proj, ed, "teste")


def _tres_porticos(portico):
    """O pórtico com o enrijecido e o VTN: cópias dele, com as cargas verticais dobradas no segundo."""
    snap, resultados, combs, avisos = portico
    p = pm.PorticoResolvido((copy.deepcopy(snap), resultados, combs, avisos))
    p.enrijecido = copy.deepcopy(snap), resultados
    dobro = ct.com_hash(replace(snap, cargas=tuple(replace(c, q=tuple(2 * v for v in c.q)) for c in snap.cargas)))
    p.vtn = dobro, cm.resolver_casos(dobro)
    return p


def _com_indices(snap) -> bool:
    return any(k not in snap.__dataclass_fields__ for k in snap.__dict__)


def test_os_indices_se_refazem_iguais(caso):
    snap = copy.deepcopy(caso[2][0])
    antes = cm._indice(snap)
    no = snap.no(snap.nos[-1].id)
    assert _com_indices(snap)
    snap.soltar_indices()
    assert not _com_indices(snap) and snap == caso[2][0]
    assert cm._indice(snap) == antes and snap.no(no.id) is no


def test_esforcos_iguais_com_um_portico_por_vez(caso, monkeypatch):
    proj, ed, portico = caso
    fica, sai = _tres_porticos(portico), _tres_porticos(portico)
    antes = pm.esforcos_do_dimensionamento(proj, ed, fica)
    assert all(map(_com_indices, (fica[0], fica.enrijecido[0], fica.vtn[0])))
    monkeypatch.setattr(pe, "grande", lambda _s: True)
    mapa_do_auxiliar, vistos = pm.mapa_do_auxiliar, []

    def mapa(projeto, edificio, p, qual, *a):
        vistos.append((qual, *map(_com_indices, (p[0], p.enrijecido[0]))))
        return mapa_do_auxiliar(projeto, edificio, p, qual, *a)
    monkeypatch.setattr(pm, "mapa_do_auxiliar", mapa)
    depois = pm.esforcos_do_dimensionamento(proj, ed, sai)
    assert vistos == [("enrijecido", False, False), ("vtn", False, False)]
    assert not _com_indices(sai.vtn[0])
    assert repr(depois) == repr(antes) and depois[0]
