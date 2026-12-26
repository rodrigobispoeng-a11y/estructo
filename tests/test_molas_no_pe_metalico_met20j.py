"""MET.20j: as molas da fundação lançada no pé das barras de aço (D-3550).

Oráculos: a estática do poste (peso, F·h) e o balanço com a base elástica, δ = F·h³/(3·E·I) + F/(k·A) + F·(h + H)²/(k·I), com k o CRV da sapata (Hibbeler,
*Resistência dos materiais*, 7.ª ed., cap. 12, mais o corpo rígido da base); o mesmo bloco sob um pilar de concreto; e a barra articulada no lugar do nó.
"""
from dataclasses import replace

import pytest

from estructo.analitico import combinacoes as ac
from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.aplicacao import catalogo as cat
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.fundacoes.blocos import processamento as bp
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.fundacoes.interacao import portico_com_fundacao as pf
from estructo.fundacoes.sapatas import processamento as sp
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import nos_metalicos as nm
from tests.test_fundacao_das_barras_met20i import W, _peso, _poste, _sapata
from tests.test_fundacao_trelicado_met20f2 import _excentrico
from tests.test_nos_e_barras_met20g import _b, _no, _vazio
from tests.test_portico_blocos_vizinhos_se3d import furo
from tests.test_sapata_portico_se3f import crv


def _com_molas(p, e, modelo=3, **criterios):
    e.pavimentos[0].sondagens.append(furo("SP-01", 3.0, 10))
    novos = {"portico_molas_dos_blocos": float(modelo), **criterios}
    p.criterios = [c for c in p.criterios if c.chave not in novos] + [Criterio(k, v, "edifício", e.id) for k, v in novos.items()]


def _bloco(e, ids, **k):
    cm.aplicar(e, cat.criar_bloco(e, e.pavimentos[0].id, ids, **{"estacas": 4, "diametro": 40.0, "espacamento": 3.0, **k}))
    b = e.pavimentos[0].blocos[-1]
    b.estacas = [replace(x, comprimento=8.5) for x in b.estacas]
    return b


def _avisos(snap, codigo=mbl.CODIGO):
    return [d.mensagem for d in snap.diagnosticos if d.codigo == codigo]


def _topo(port, caso, z, x=None):
    snap, res = port[:2]
    n = next(n for n in snap.nos if abs(n.z - z) < 1e-6 and (x is None or abs(n.x - x) < 1e-6))
    return res[caso].deslocamentos[n.id]


def _caso_da_carga(port):
    return next(c.id for c in port[0].casos if c.id != "PP" and any(q.caso == c.id for q in port[0].cargas_nodais))


def test_poste_na_sapata_a_mao():
    p, e, barras = _poste()
    s = _sapata(e, [barras[0].id])
    fixo = _topo(port := pdm.portico_resolvido(p, e), _caso_da_carga(port), 5.0)[0]
    _com_molas(p, e)
    port = pdm.portico_resolvido(p, e)
    [v] = port[0].vinculos
    k, h = crv(e, 2.0, 2.0, s.altura), s.altura
    assert v.restricoes == (False,) * 6 and dict(v.molas)["UZ"] == pytest.approx(k * 4.0, rel=2e-3)
    caso = _caso_da_carga(port)
    inercia = 2.0 ** 4 / 12.0
    assert _topo(port, caso, 5.0)[0] - fixo == pytest.approx(10.0 / (k * 4.0) + 10.0 * (5.0 + h) ** 2 / (k * inercia), rel=0.02)
    assert len(_avisos(port[0])) == 1 and "SP-01" in _avisos(port[0])[0] and not _avisos(port[0], "K2-BASE-SEM-MOLA")
    a = sp.acoes_do_portico(p, e, port)
    r = a.acoes["CAR1"][barras[0].id]
    assert (r.N, r.Vx, r.My) == pytest.approx((_peso(*barras), 10.0, 50.0), rel=2e-3)
    assert sp.processar(p, e, acoes=a).sapatas[s.id].resultado is not None


def test_poste_na_interacao_solo_estrutura():
    """A janela da interação e o pórtico com a fundação junto aceitam a sapata sob a barra de aço: recalque N/(k·A) com o peso da sapata."""
    p, e, barras = _poste()
    s = _sapata(e, [barras[0].id])
    _com_molas(p, e)
    m = mc.calcular(p, e, pdm.portico_resolvido, sapatas=True)
    [x] = m.sapatas_no_solo
    assert m.completo and x.pilares == (barras[0].nome,)
    snap, res, _c, _a = pf.montar(p, e, pdm.portico_resolvido(p, e))
    assert any(b.tipo == pf.MALHA for b in snap.barras)
    desce = min(d[2] for n, d in res["PP"].deslocamentos.items() if n.startswith("SM-"))
    assert -desce == pytest.approx((_peso(*barras) + x.peso) / (crv(e, 2.0, 2.0, s.altura) * 4.0), rel=0.02)


@pytest.mark.parametrize("modelo", [1, 2, 3])
def test_bloco_da_as_mesmas_molas_do_pilar_de_concreto(modelo):
    from estructo.analitico import portico
    from estructo.modelo.elementos import LancePilar, Pilar
    p, e, barras = _poste()
    b = _bloco(e, [barras[0].id])
    _com_molas(p, e, modelo)
    [v] = (snap := portico.gerar(p, e)).vinculos
    assert not _avisos(snap, "K2-BASE-SEM-MOLA")
    e.barras_metalicas.clear()
    e.nos_metalicos.clear()
    fund, cob = e.pavimentos[0], e.pavimentos[-1]
    e.pilares.append(Pilar("P1", x=2.0, y=3.0, insercao="Centro", nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
                           lances=[LancePilar(x.id, b=0.2, h=0.3) for x in e.pavimentos[1:]]))
    b.pilares = [e.pilares[-1].id]
    [c] = portico.gerar(p, e).vinculos
    do_solo = ("UX", "UY", "UZ", "RX", "RY") + (("RZ",) if modelo == 3 else ())
    assert {k: dict(v.molas)[k] for k in do_solo} == pytest.approx({k: dict(c.molas)[k] for k in do_solo}, rel=1e-6)
    assert [x[:2] for x in v.acopladas] == [x[:2] for x in c.acopladas]


def _quadro(articular_no: bool, modelo=3):
    """Pórtico de 6 m com 10 kN em X no canto; os pés articulados pelo nó ou pela barra."""
    p, e = _vazio()
    postes = [_b(e, (x, 0.0, 0.0), (x, 0.0, 5.0), perfil=W, funcao=bm.PILAR, articulada_inicio=not articular_no) for x in (0.0, 6.0)]
    _b(e, (0.0, 0.0, 5.0), (6.0, 0.0, 5.0), perfil=W)
    _no(e, (0.0, 0.0, 5.0), nm.OUTRO, restricoes=(False, True, False, False, False, False), cargas=[dict(fx=10.0)])
    _no(e, (6.0, 0.0, 5.0), nm.OUTRO, restricoes=(False, True, False, False, False, False))
    for x in (0.0, 6.0) if articular_no else ():
        _no(e, (x, 0.0, 0.0), nm.ARTICULADO)
    for b in postes:
        _sapata(e, [b.id])
    _com_molas(p, e, modelo)
    return p, e, postes, pdm.portico_resolvido(p, e)


def test_no_articulado_vale_como_a_barra_articulada():
    (_p, _e, _b1, no), (p, e, postes, barra) = _quadro(True), _quadro(False)
    caso = _caso_da_carga(no)
    assert _topo(no, caso, 5.0, 0.0) == pytest.approx(_topo(barra, caso, 5.0, 0.0), rel=1e-9)
    assert len([v for v in no[0].vinculos if v.acopladas]) == 2 and not _avisos(no[0], "K2-BASE-SEM-MOLA")
    r = sp.acoes_do_portico(p, e, barra).acoes["CAR1"]
    assert sum(r[b.id].Vx for b in postes) == pytest.approx(10.0, rel=1e-6)
    for b in postes:                         # sem momento, só o do cortante no próprio nó
        assert abs(r[b.id].My) < 1e-6
    # o par das normais equilibra a força no alto: 10·5/6
    assert (r[postes[1].id].N - r[postes[0].id].N) / 2 == pytest.approx(10.0 * 5.0 / 6.0, rel=1e-3)


def test_vinculo_personalizado_do_no_fica():
    p, e, barras = _poste()
    _no(e, (2.0, 3.0, 0.0), nm.OUTRO, restricoes=(True, True, True, True, True, False))
    _sapata(e, [barras[0].id])
    _com_molas(p, e)
    from estructo.analitico import portico
    snap = portico.gerar(p, e)
    [v] = snap.vinculos
    assert v.restricoes == (True, True, True, True, True, False) and not v.molas
    [aviso] = _avisos(snap)
    assert barras[0].nome in aviso and "vínculo informado no nó" in aviso and barras[0].nome in _avisos(snap, "K2-BASE-SEM-MOLA")[0]


@pytest.mark.parametrize("modelo", [1, 3])
@pytest.mark.parametrize("valores", [{}, {"banzos": "4"}])
def test_pilar_trelicado_com_um_apoio_no_centro(valores, modelo):
    """A estática é a da base fixa: N = 30 kN + o peso das barras e M = (30 + peso da viga)·0,80 m."""
    p, e, viga = _excentrico(**valores)
    (q,) = cj.pilares_da_fundacao(e)
    _bloco(e, [q.id])
    _com_molas(p, e, modelo)
    port = pdm.portico_resolvido(p, e)
    [v] = port[0].vinculos
    no = port[0].no(v.no)
    assert (no.x, no.y) == pytest.approx((q.x, q.y), abs=1e-6) and dict(v.molas)["UZ"] > 0.0
    r = bp.acoes_do_portico(p, e, port).acoes["CAR1"][q.id]
    assert r.N == pytest.approx(30.0 + _peso(*e.barras_metalicas), rel=2e-3)
    assert r.My == pytest.approx((30.0 + _peso(viga)) * 0.80, rel=2e-3) and max(abs(r.Mx), abs(r.Vx), abs(r.Vy)) < 1e-6
    assert ac.posicoes_das_bases(port[0])[q.id] == pytest.approx((q.x, q.y), abs=1e-6)


def _dois_postes():
    """Dois postes soltos, a 1,5 m, com 40 kN num e 10 kN em X no outro."""
    p, e = _vazio()
    postes = [_b(e, (x, 0.0, 0.0), (x, 0.0, 4.0), perfil=W, funcao=bm.PILAR) for x in (0.0, 1.5)]
    _no(e, (0.0, 0.0, 4.0), cargas=[dict(fz=40.0)])
    _no(e, (1.5, 0.0, 4.0), cargas=[dict(fx=10.0)])
    return p, e, postes


@pytest.mark.parametrize("modelo, criterios, apoios", [(1, {}, 1), (3, {}, 1), (3, {"portico_bloco_das_estacas": "flexível"}, 2)])
def test_dois_postes_no_mesmo_bloco(modelo, criterios, apoios):
    p, e, postes = _dois_postes()
    _bloco(e, [b.id for b in postes])
    _com_molas(p, e, modelo, **criterios)
    port = pdm.portico_resolvido(p, e)
    assert len(port[0].vinculos) == apoios
    r = bp.acoes_do_portico(p, e, port).acoes["CAR1"]
    a, b = (r[x.id] for x in postes)
    assert (a.N, a.Vx, a.My) == pytest.approx((_peso(postes[0]) + 40.0, 0.0, 0.0), rel=2e-3, abs=1e-6)
    assert (b.N, b.Vx, b.My) == pytest.approx((_peso(postes[1]), 10.0, 40.0), rel=2e-3)


def test_dois_postes_na_sapata_associada():
    p, e, postes = _dois_postes()
    cm.aplicar(e, cat.criar_sapata(e, e.pavimentos[0].id, [b.id for b in postes], tipo="Associada", aba=60.0))
    e.pavimentos[0].sapatas[-1].tensao_admissivel = 200.0
    _com_molas(p, e)
    port = pdm.portico_resolvido(p, e)
    assert sum(bool(v.entre_nos) for v in port[0].vinculos) == 1 and len(port[0].vinculos) == 2
    r = sp.acoes_do_portico(p, e, port).acoes["CAR1"]
    assert (r[postes[0].id].N, r[postes[1].id].My) == pytest.approx((_peso(postes[0]) + 40.0, 40.0), rel=2e-3)


@pytest.mark.parametrize("modelo", [1, 3])
def test_trelicado_e_pilar_de_concreto_no_mesmo_bloco(modelo):
    """O apoio é um só, e cada um recebe o seu."""
    from estructo.modelo.elementos import LancePilar, Pilar
    p, e, viga = _excentrico()
    (q,) = cj.pilares_da_fundacao(e)
    fund, cob = e.pavimentos[0], e.pavimentos[-1]
    c = Pilar("P9", x=q.x, y=q.y + 1.5, insercao="Centro", nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
              lances=[LancePilar(x.id, b=0.2, h=0.4) for x in e.pavimentos[1:]])
    e.pilares.append(c)
    _bloco(e, [q.id, c.id])
    _com_molas(p, e, modelo)
    port = pdm.portico_resolvido(p, e)
    assert len(port[0].vinculos) == 1
    r = bp.acoes_do_portico(p, e, port).acoes["CAR1"]
    assert r[q.id].N == pytest.approx(30.0 + _peso(*e.barras_metalicas), rel=2e-3) and r[q.id].My == pytest.approx((30.0 + _peso(viga)) * 0.80, rel=2e-3)
    alto = max(n.z for n in port[0].nos if any(o.elemento_id == c.id for o in n.origem))
    assert r[c.id].N == pytest.approx(0.2 * 0.4 * alto * 25.0, rel=0.01) and abs(r[c.id].My) < 1e-6


def test_reacoes_refazem_as_molas_das_estacas():
    """SE.3e no pé de aço: a carga por estaca é a do poste com o peso do bloco, dividida por quatro."""
    p, e, barras = _poste()
    b = _bloco(e, [barras[0].id])
    _com_molas(p, e)
    port = pdm.portico_resolvido(p, e)
    assert mbl.cargas_usadas(port[0])[b.id] == pytest.approx((_peso(*barras) + mbl.peso_do_bloco(b)) / 4, rel=2e-3)


def test_verificacao_dos_perfis_com_as_molas():
    """A base segue travada para a flambagem: no poste isostático, com os mesmos esforços, o aproveitamento é o da base fixa."""
    from estructo import execucao_global as eg
    p, e, barras = _poste()
    _sapata(e, [barras[0].id])
    antes = eg.executar(p, e, ("metalicas",), detalhar=False)
    _com_molas(p, e)
    depois = eg.executar(p, e, ("metalicas",), detalhar=False)
    assert not antes.erros and not depois.erros
    a, d = (x.metalicas.perfis[0] for x in (antes, depois))
    assert a.verificado and d.verificado and (d.aproveitamento, d.ok) == (pytest.approx(a.aproveitamento, rel=1e-3), a.ok)


def test_criterio_desligado_nada_muda():
    from estructo.analitico import portico
    p, e, barras = _poste()
    _sapata(e, [barras[0].id])
    [v] = portico.gerar(p, e).vinculos
    assert v.restricoes == (True,) * 6 and not v.molas and v.origem[1].motivo == ct.BASE_TRELICADO
