"""SE.7c: o pórtico com a fundação junto. Oráculo: o solver resolve de uma vez todas as barras e molas, sem a condensação."""
from dataclasses import replace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.analitico.solver import snapshot as ss
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import portico_com_fundacao as pf
from tests.test_modelo_conjunto_se7 import quatro, resolver
from tests.test_portico_blocos_vizinhos_se3d import edificio, furo
from tests.test_portico_molas_dos_blocos_p12e6 import QUATRO, _edificio
from tests.test_portico_molas_reacoes_se3e import PESO

FORCAS = {"PP": [(0.0, 1000.0)], "Variável": [(35.0, 200.0)]}
MOLAS = (("portico_molas_vertical_minimo", 0.5), ("portico_molas_horizontal_minimo", 0.5), ("portico_molas_vertical_maximo", 2.0),
         ("portico_molas_horizontal_maximo", 2.0))


def montado(ed, projeto, modelo=mbl.MINIMO, forcas=FORCAS):
    p = mc.com_fundacao_discretizada(projeto, ed)
    return pf.montar(p, ed, resolver(forcas)(p, ed), modelo)


def direto(snap, resultado):
    """O snapshot resolvido inteiro: as estacas como barras comuns e as molas das cabeças, que o elo rígido não aceita em dois nós, levadas ao
    nó da base por TᵀkT."""
    elos = {b.no_j: b.no_i for b in snap.barras if b.id.startswith("ES-") and b.tipo == "elo_rigido"}
    somas, vinculos = {no: np.zeros((6, 6)) for no in elos.values()}, []
    for v in snap.vinculos:
        k = np.diag([dict(v.molas).get(g, 0.0) for g in ct.GLS])
        if v.no in elos:
            a, b = snap.no(elos[v.no]), snap.no(v.no)
            x, y, z = b.x - a.x, b.y - a.y, b.z - a.z
            t = np.eye(6)
            t[:3, 3:] = [[0.0, z, -y], [-z, 0.0, x], [y, -x, 0.0]]
            somas[a.id] += t.T @ k @ t
        elif v.no in somas:
            assert not any(v.restricoes)
            somas[v.no] += k
        else:
            vinculos.append(v)
    for no, k in somas.items():
        acopladas = tuple((ct.GLS[a], ct.GLS[c], float(k[a, c])) for a in range(6) for c in range(a + 1, 6) if k[a, c])
        vinculos.append(ct.Vinculo(f"V-{no}", no, (False,) * 6, tuple((g, float(k[a, a])) for a, g in enumerate(ct.GLS)), "", False, (), None,
                                   acopladas))
    e30 = ss.modulos(30.0)[0]
    materiais = tuple(ct.MaterialAnalitico(m, 30.0, "", e / e30) for m, (e, _g) in resultado.modulos.items() if m.startswith("ES-"))
    barras = tuple(replace(b, tipo="portico") if b.tipo == pf.ESTACA else b for b in snap.barras)
    return cm.resolver_casos(ct.com_hash(replace(snap, vinculos=tuple(vinculos), barras=barras, materiais=(*snap.materiais, *materiais))))


def _perto(a, b):
    assert set(a) >= set(b) or set(b) >= set(a)
    for grupos in (slice(0, 3), slice(3, 6)):
        x, y = (np.array([d[k][grupos] for k in sorted(set(a) & set(b))]) for d in (a, b))
        assert np.abs(x - y).max() <= 1e-7 * np.abs(y).max()


@pytest.mark.parametrize("modelo", [mbl.MINIMO, mbl.MAXIMO])
def test_igual_ao_portico_resolvido_com_todas_as_barras_e_molas(modelo):
    """Quatro estacas, força horizontal e vertical no topo do pilar: deslocamentos de todos os nós e esforços de todas as barras."""
    ed, projeto, _m = quatro(fatores=MOLAS)
    snap, res, _c, _a = montado(ed, projeto, modelo)
    r = res["Variável"]
    d = direto(snap, r)["Variável"]
    _perto(r.deslocamentos, d.deslocamentos)
    assert set(r.esforcos) == set(d.esforcos)
    esc = max(abs(v) for f in d.esforcos.values() for v in f)
    for b, f in d.esforcos.items():
        assert r.esforcos[b] == pytest.approx(f, abs=1e-7 * esc), b
        assert np.allclose(np.array(r.eixos[b]), np.array(d.eixos[b]))
        assert r.locais[b] == pytest.approx(d.locais[b], abs=1e-9)


@pytest.mark.parametrize("casos", [{"excentricidade": 0.25, "angulo": 30.0}, {"dois": True}])
def test_igual_ao_direto_no_bloco_girado_excentrico_e_com_dois_pilares(casos):
    ed, _p, projeto = _edificio(QUATRO, modelo=0, **casos)
    n = 2 if "dois" in casos else 1
    snap, res, _c, _a = montado(ed, projeto, forcas={"PP": [(0.0, 500.0)] * n, "Variável": [(35.0, 200.0), (-10.0, 90.0)][:n]})
    d = direto(snap, res["Variável"])["Variável"]
    _perto(res["Variável"].deslocamentos, d.deslocamentos)
    esc = max(abs(v) for f in d.esforcos.values() for v in f)
    for b, f in d.esforcos.items():
        assert res["Variável"].esforcos[b] == pytest.approx(f, abs=1e-6 * esc)


def test_igual_ao_direto_na_estaca_unica():
    """Uma estaca: o giro do critério em torno do eixo vertical continua no nó da base."""
    ed, projeto = edificio([furo("SP-01", 3.0, 10)])
    snap, res, _c, _a = montado(ed, projeto, forcas={"PP": [(0.0, 200.0)], "Variável": [(12.0, 60.0)]})
    d = direto(snap, res["Variável"])["Variável"]
    _perto(res["Variável"].deslocamentos, d.deslocamentos)
    for b, f in d.esforcos.items():
        assert res["Variável"].esforcos[b] == pytest.approx(f, abs=1e-5)


def test_reacoes_do_solo_em_equilibrio():
    """A soma das reações dos nós das estacas é a carga do pórtico; no peso próprio, mais o peso do bloco. O momento na base também fecha."""
    ed, projeto, _m = quatro()
    snap, res, _c, _a = montado(ed, projeto)
    for caso, fx, fz in (("PP", 0.0, 1000.0 + PESO), ("Variável", 35.0, 200.0)):
        nos = {n.id: n for n in snap.nos}
        r = np.array(list(res[caso].reacoes.values()))
        p = np.array([(nos[n].x, nos[n].y, nos[n].z) for n in res[caso].reacoes])
        assert r[:, :3].sum(axis=0) == pytest.approx((-fx, 0.0, fz), abs=1e-5)
        assert (np.cross(p, r[:, :3]).sum(axis=0) + r[:, 3:].sum(axis=0))[1] == pytest.approx(-fx * 3.0, abs=1e-5)


def test_mesmos_esforcos_da_janela_da_interacao():
    """Normal e momentos das barras das estacas = `ModeloConjunto.esforcos`, na combinação de ELU (com o peso do bloco)."""
    ed, projeto, m = quatro(FORCAS)
    snap, res, combs, _a = montado(ed, projeto)
    [e] = m.elementos
    c = next(c for c in combs if c.nome == "ELU1")
    total = cm.combinar(res, c)
    for i, esf in enumerate(m.esforcos(e.id, "ELU1")):
        fuste = [b for b in snap.barras if b.tipo == pf.ESTACA and b.origem[0].elemento_id == pf.elemento_da_estaca(ed.pavimentos[0].blocos[0], i)]
        f = np.array([total.esforcos[b.id] for b in fuste])
        assert f[:, 0] == pytest.approx(esf.n, rel=1e-6)                       # força em x na ponta de baixo: compressão positiva
        assert np.abs(f[:, 11]) == pytest.approx(np.abs(esf.mx[:-1]), abs=1e-5)
        assert np.abs(f[:, 10]) == pytest.approx(np.abs(esf.my[:-1]), abs=1e-5)


def test_modelos_e_nomes():
    ed, projeto, _m = quatro()
    assert pf.modelos(projeto, ed) == (mbl.MINIMO,)
    ed, projeto, _m = quatro(fatores=MOLAS)
    assert pf.modelos(projeto, ed) == (mbl.MINIMO, mbl.MAXIMO)
    b = ed.pavimentos[0].blocos[0]
    assert pf.nomes(ed)[pf.elemento_da_estaca(b, 2)] == "B1 E2" and pf.nomes(ed)[b.id] == "B1"
    ed.pavimentos[0].blocos.clear()
    assert pf.modelos(projeto, ed) == ()
