"""SE.10c (D-2862): o efeito mútuo entre o radier e as outras fundações na bacia de recalques.

Oráculos: Boussinesq (carga pontual no semiespaço, w = P(1+ν)/(2πE)·[z²/R³ + 2(1−ν)/R]; Poulos e Davis, 1974, 2.1) somada à mão camada a camada; o
corpo rígido sobre molas (o plano dos mínimos quadrados) e a viga sobre base elástica resolvida por diferenças finitas."""
import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import bases, fundacoes_rasas, perfis, radier_vizinhas
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo import sapatas as sm
from tests.test_portico_blocos_vizinhos_se3d import furo
from tools.obra_padrao_radier_tqs import projeto_radier


def fonte_retangular(pressao, *, giro=0.0, lx=6.0, ly=4.0, kv=15000.0):
    """Radier de `lx` × `ly` em (10, 5), malha de 0,5 m; `pressao(u, v)` em kPa."""
    d = 0.5
    u, v = (g.ravel() for g in np.meshgrid(np.arange(-lx / 2 + d / 2, lx / 2, d), np.arange(-ly / 2 + d / 2, ly / 2, d)))
    c, s = math.cos(giro), math.sin(giro)
    nos, areas = np.column_stack((10.0 + u * c - v * s, 5.0 + u * s + v * c)), np.full(len(u), d * d)
    base = radier_vizinhas.retangulo_equivalente("R", nos, areas, -0.6)
    solo = bases.solo(base, [perfis_do_furo()], kv=kv, tensao=1.0)
    return radier_vizinhas.FonteDoRadier(base, solo, nos, areas, {"C": pressao(u, v) * areas}), nos, areas


def perfis_do_furo():
    [p] = perfis.do_edificio(SimpleNamespace(pavimentos=[SimpleNamespace(cota=0.0, sondagens=[furo("SP-01", 0.0, 10)])]))
    return p


def boussinesq(fonte, nos, forcas, ponto, abaixo=0.0):
    """Recalque sem o ajuste ao kv: em cada camada, a diferença do deslocamento vertical entre as duas faces dela."""
    [m] = fonte.solo.meios
    r2 = ((nos - ponto) ** 2).sum(axis=1)

    def w(z, e, nu):
        rr = np.sqrt(r2 + z * z)
        return float((forcas * (1.0 + nu) / (2.0 * math.pi * e) * (z * z / rr ** 3 + 2.0 * (1.0 - nu) / rr)).sum())
    total = 0.0
    for c in m.camadas:
        z0, z1 = max(c.topo - m.prof, abaixo, 0.0), min(c.base, m.limite) - m.prof
        if z1 > z0:
            total += w(z0, 1000.0 * c.es, c.nu) - w(z1, 1000.0 * c.es, c.nu)
    return total


@pytest.mark.parametrize("giro", (0.0, math.radians(30.0)))
def test_retangulo_equivalente(giro):
    fonte, _n, areas = fonte_retangular(lambda u, v: 100.0 + 0.0 * u, giro=giro)
    b = fonte.base
    assert (b.x, b.y, b.bx, b.by) == pytest.approx((10.0, 5.0, 6.0, 4.0)) and b.angulo % 180.0 == pytest.approx(math.degrees(giro), abs=1e-6)
    assert fonte.areas.sum() == pytest.approx(areas.sum())


def test_o_que_o_radier_causa_fora_dele_contra_boussinesq():
    """Pressão que cresce de um lado para o outro. O tamanho: com pressão uniforme q, a média do radier é q ÷ kv."""
    kv = 15000.0
    fonte, nos, areas = fonte_retangular(lambda u, v: 100.0 + 20.0 * u, giro=0.4, kv=kv)
    fina = 0.0625                                                    # m: a média do próprio radier, com pontos fora das cargas
    medio = np.mean([boussinesq(fonte, *_fino(nos, fina), p) for p in nos])
    forcas = np.array([fonte.forcas["C"]]).sum()
    assert forcas == pytest.approx(100.0 * 24.0)
    q = (100.0 + 20.0 * ((nos - (10.0, 5.0)) @ (math.cos(0.4), math.sin(0.4)))) * areas
    pontos = np.array([(15.0, 5.0), (10.0, 9.0), (4.0, 1.0), (20.0, 12.0)])
    for abaixo in (0.0, 4.0):
        w = fonte.causado(["C"], pontos, None if not abaixo else fonte.base.cota - abaixo)[0]
        esperado = [max(boussinesq(fonte, nos, q, p, abaixo), 0.0) / medio / kv for p in pontos]
        assert w == pytest.approx(esperado, rel=0.02, abs=2e-7)
    assert w[0] > 0.0


def _fino(nos, d):
    """1 kPa em cada quadrado de 0,5 m, em 64 cargas."""
    c, s = math.cos(0.4), math.sin(0.4)
    a = (np.arange(8) + 0.5) * d - 0.25
    dd = np.array([(u * c - v * s, u * s + v * c) for u in a for v in a])
    return (nos[:, None, :] + dd[None]).reshape(-1, 2), np.full(64 * len(nos), d * d)


def test_a_media_do_radier_com_pressao_uniforme_e_q_sobre_kv():
    fonte, nos, areas = fonte_retangular(lambda u, v: 80.0 + 0.0 * u)
    assert float(areas @ fonte.causado(["C"], nos)[0] / areas.sum()) == pytest.approx(80.0 / 15000.0, rel=1e-6)


def test_no_solto_nao_levanta_as_vizinhas():
    fonte, _n, _a = fonte_retangular(lambda u, v: np.where(u > 0.0, 50.0, -50.0))
    assert fonte.forcas["C"].sum() == pytest.approx(50.0 * 12.0)


def test_estaca_do_radier_sem_sondagem_carrega_o_solo():
    fonte, nos, areas = fonte_retangular(lambda u, v: 0.0 * u)
    e = radier_vizinhas.EstacaDoRadier(11.0, 5.5, 0.4, -10.0, {"C": 500.0})
    com = radier_vizinhas.FonteDoRadier(fonte.base, fonte.solo, nos, areas, {"C": np.zeros(len(nos))}, [e])
    assert com.forcas["C"].sum() == pytest.approx(500.0)
    assert np.hypot(*(com.centros[int(np.argmax(com.forcas["C"]))] - (1.0, 0.5))) < 0.5


# --- o edifício -----------------------------------------------------------------------------------------------------------
def edificio(modelo="VI", *, estacas=(), h=0.60, sondagem=True):
    """O radier de 7,5 × 7 m sob P1 a P4 e, ao lado, as sapatas isoladas dos pilares P5 e P6."""
    projeto = projeto_radier(h=h)
    ed = projeto.edificios[0]
    ed.modelo_estrutural = modelo
    fund = ed.pavimentos[0]
    fund.lajes[0].contorno = [(0.0, 0.0), (7.5, 0.0), (7.5, 7.0), (0.0, 7.0)]
    fund.lajes[0].estacas = list(estacas)
    for p in ed.pilares[4:]:
        fund.sapatas.append(sm.sapata_sob_pilares(ed, fund.id, [p.id], "Isolada", dimensoes=(1.6, 1.6), nome=f"S{p.nome}"))
        p.nasce_em = "Fundação"
    if sondagem:
        fund.sondagens.append(furo("SP-01", 0.0, 10, fund.cota))
    return projeto, ed


def recalque(b):
    return {p.ponto.nome: p.ponto.w for p in b.pilares}


@pytest.fixture(scope="module", params=("VI", "IV"))
def conjunto(request):
    projeto, ed = edificio(request.param)
    return projeto, ed, mc.calcular(projeto, ed)


def test_radier_e_sapatas_um_no_outro(conjunto):
    _p, _ed, m = conjunto
    [r], (a5, a6) = m.rasas.radiers, m.rasas.apoios
    assert r.fonte is not None and r.placa is not None and not r.motivo
    caso = [("CAR1", m.modelos[0])]
    x = ba._Recalques(m, caso)
    # a reação do solo é a carga que desce ao radier
    w = r.recalques["CAR1"]
    assert r.fonte.forcas["CAR1"].sum() == pytest.approx(float(r.placa.solo @ w), rel=1e-9)
    # a sapata: o recalque dela com a vizinha mais a média do que o radier causa no fundo dela
    so = bases.recalques([a5.base, a6.base], [a5.solo, a6.solo], [[a.cargas["CAR1"][0] for a in (a5, a6)]])[0]
    b = ba.calcular(m, "CAR1", m.modelos[0])
    for a, sozinha in ((a5, so[0]), (a6, so[1])):
        do_radier = float(r.fonte.causado(["CAR1"], a.base.malha(), a.base.cota).mean())
        [(_i, nome, px, py)] = a.pilares
        u, v = a.base.locais([(px, py)])[0]
        assert do_radier > 1e-4
        assert recalque(b)[nome] == pytest.approx(sozinha + do_radier + a.pelo_giro("CAR1", u, v), rel=1e-6)
    # o radier: as molas em equilíbrio com o recalque do solo imposto (a soma das reações não muda) e nó a nó somado ao dele
    no_solo = bases.bacia(x.bases, x.solos, x.das_bases, r.nos, r.cota)[0]
    dw = x.nos_radiers[0][0] - w
    assert r.placa.solo @ dw == pytest.approx(r.placa.solo @ no_solo, rel=1e-3)      # no Modelo VI, sem o giro do solo debaixo da seção do pilar
    for eixo in (0, 1):
        assert (r.placa.solo * r.nos[:, eixo]) @ (dw - no_solo) == pytest.approx(0.0, abs=1e-3 * float(r.placa.solo @ no_solo) * 7.0)
    assert dw.max() < no_solo.max() and np.abs(dw - no_solo).max() > 1e-5         # a laje alisa o pico junto da vizinha
    p3 = next(p for p in r.pilares if p[1] == "P3")
    assert recalque(b)["P3"] == pytest.approx(float((w + dw)[r.mais_perto(p3[2:])]), rel=1e-9)
    assert not ba.radiers_sem_interacao(m)


def test_mapa_com_a_soma_fora_do_radier_e_a_laje_dentro(conjunto):
    _p, _ed, m = conjunto
    [r], apoios = m.rasas.radiers, m.rasas.apoios
    b = ba.calcular(m, "CAR1", m.modelos[0])
    fora = [(j, i) for j, y in enumerate(b.ys) for i, x in enumerate(b.xs) if x > 7.6][::9]
    pontos = [(b.xs[i], b.ys[j]) for j, i in fora]
    esperado = r.fonte.causado(["CAR1"], pontos)[0] + bases.bacia([a.base for a in apoios], [a.solo for a in apoios],
                                                                 [[a.cargas["CAR1"][0] for a in apoios]], pontos)[0]
    assert [b.w[j, i] for j, i in fora] == pytest.approx(esperado, rel=1e-9)
    j, i = int(np.argmin(abs(b.ys - 3.5))), int(np.argmin(abs(b.xs - 3.5)))
    laje = ba._Recalques(m, [("CAR1", m.modelos[0])]).nos_radiers[0][0]
    perto = laje[np.hypot(*(r.nos - (b.xs[i], b.ys[j])).T) < 0.8]
    assert perto.min() - 1e-9 <= b.w[j, i] <= perto.max() + 1e-9


def test_laje_rigida_segue_o_plano_e_a_flexivel_o_solo():
    """Laje de 60 m de espessura: o plano dos mínimos quadrados, com as molas por peso. De 1 mm: o próprio recalque do solo."""
    projeto, ed = edificio("IV")
    [r] = mc.calcular(projeto, ed).rasas.radiers
    x, y = r.nos.T
    w = 0.010 * np.exp(-((x - 7.5) ** 2 + (y - 3.0) ** 2) / 4.0)
    k = r.placa.solo
    a = np.column_stack((np.ones(len(x)), x, y))
    plano = a @ np.linalg.solve(a.T @ (k[:, None] * a), a.T @ (k * w))
    snap = r.placa.snap
    for fator, esperado, folga in ((1e6, plano, 2e-5), (1e-9, w, 2e-5)):
        placa = replace(r.placa, snap=replace(snap, secoes=tuple(replace(s, iy=s.iy * fator, iz=s.iz * fator, j=s.j * fator) for s in snap.secoes)))
        assert placa.acomodar(w[None, :], np.zeros((1, 0)))[0] == pytest.approx(esperado, abs=folga)


def test_faixa_de_laje_contra_a_viga_sobre_base_elastica():
    """Recalque do solo que só varia em x: a laje, com ν = 0 na grelha, é a viga EI·u'''' + k·u = k·w de pontas livres, por diferenças finitas."""
    projeto, ed = edificio("IV")
    [r] = mc.calcular(projeto, ed).rasas.radiers
    x = r.nos[:, 0]

    def do_solo(s):
        return 0.010 * np.exp(-((s - 7.5) / 1.5) ** 2)
    u = r.placa.acomodar(do_solo(x)[None, :], np.zeros((1, 0)))[0]
    from estructo.normas import materiais_6118 as mat
    ei, kv = mat.modulo_secante(30.0) * 1000.0 * 0.60 ** 3 / 12.0, 20000.0
    n = 301
    s, d = np.linspace(0.0, 7.5, n), 7.5 / (n - 1)
    d2 = np.zeros((n, n))
    for i in range(1, n - 1):                                       # curvatura nos pontos de dentro; nas pontas M = 0
        d2[i, i - 1:i + 2] = np.array([1.0, -2.0, 1.0]) / d ** 2
    peso = np.full(n, d)
    peso[[0, -1]] = d / 2.0
    viga = np.linalg.solve(ei * d * d2.T @ d2 + kv * np.diag(peso), kv * peso * do_solo(s))
    meio = np.abs(r.nos[:, 1] - 3.5) < 1.0
    assert u[meio] == pytest.approx(np.interp(x[meio], s, viga), abs=0.04 * viga.max())


def test_radier_estaqueado_e_sapatas():
    from estructo.modelo.elementos import EstacaRadier
    projeto, ed = edificio("VI", estacas=[EstacaRadier("E1", x=3.3, y=3.4, diametro=0.4, comprimento=8.0), EstacaRadier("E2", x=6.6, y=3.4, diametro=0.4, comprimento=8.0)])
    m = mc.calcular(projeto, ed)
    [r] = m.rasas.radiers
    assert len(r.estacas) == 2 and all(e.fonte is not None and e.cargas["CAR1"] > 0.0 for e in r.estacas)
    ponto = [(9.0, 3.5)]
    sem = radier_vizinhas.FonteDoRadier(r.fonte.base, r.fonte.solo, r.nos, r.placa.solo / r.fonte.solo.kv, {"CAR1": r.placa.solo * r.recalques["CAR1"]})
    das_estacas = sum(e.fonte.no_terreno((e.x, e.y), 0.4, [e.cargas["CAR1"]], np.array(ponto), r.cota)[0, 0] for e in r.estacas)
    assert das_estacas > 0.0
    assert r.fonte.causado(["CAR1"], ponto, r.cota)[0, 0] == pytest.approx(sem.causado(["CAR1"], ponto, r.cota)[0, 0] + das_estacas, rel=1e-9)
    # só as pontas recalcam 1 mm: a força vertical de cada estaca, k·(w − Δ), equilibra as molas do solo
    dw = r.placa.acomodar(np.zeros((1, len(r.nos))), np.full((1, 2), 1e-3))[0]
    assert 0.0 < dw.max() < 1e-3
    x = ba._Recalques(m, [("CAR1", m.modelos[0])])
    das_sapatas = [bases.bacia(x.bases, x.solos, x.das_bases, [(e.x, e.y) for e in r.estacas], c)[0] for c in (r.cota, r.estacas[0].ponta)]
    assert (das_sapatas[1] <= das_sapatas[0]).all() and das_sapatas[1].max() < das_sapatas[0].max() and r.estacas[0].ponta == pytest.approx(r.cota + 0.05 - 8.0)
    no_solo = bases.bacia(x.bases, x.solos, x.das_bases, r.nos, r.cota)
    assert x.nos_radiers[0][0] - r.recalques["CAR1"] == pytest.approx(r.placa.acomodar(no_solo, das_sapatas[1][None, :])[0], rel=1e-9)


def test_radier_e_bloco_sobre_estacas():
    """O bloco recebe o plano do que o radier causa nas pontas dele; o radier, o que as estacas causam no fundo dele."""
    from tests.test_bacia_edificio_se10 import com_sapatas
    _ed, _p, m = com_sapatas([300.0])
    [e] = m.elementos
    antes = recalque(ba.calcular(m, "CAR1"))
    fonte, nos, areas = fonte_retangular(lambda u, v: 150.0 + 0.0 * u)
    m.rasas.radiers.append(SimpleNamespace(id="r", nome="R", pavimento_id="f", cota=-0.6, contornos=(((7.0, 3.0), (13.0, 3.0), (13.0, 7.0), (7.0, 7.0)),), nos=nos,
                                           recalques={"CAR1": np.full(len(nos), 0.01)}, pilares=(("x", "X", 10.0, 5.0),), secoes=((),), estacas=(), placa=None,
                                           fonte=fonte, motivo="", avisos=(), mais_perto=lambda p: int(np.argmin(np.hypot(*(nos - p).T)))))
    fonte.forcas["CAR1"] = 20.0 * fonte.forcas["C"]
    m._guardados.clear()
    depois = recalque(ba.calcular(m, "CAR1"))
    ponta = float(np.mean(fonte.causado(["CAR1"], [(s.x, s.y) for s in e.estacas], e.cota - e.comprimento)))
    assert ponta > 1e-5 and depois["P1"] - antes["P1"] == pytest.approx(ponta, rel=0.01)
    das_estacas = ba.do_terreno(m, nos, ba.cargas(m, [("CAR1", m.modelos[0])]), -0.6)[0]
    assert depois["X"] == pytest.approx(0.01 + das_estacas[int(np.argmin(np.hypot(*(nos - (10.0, 5.0)).T)))], rel=1e-9)


@pytest.mark.parametrize("modelo", ("VI", "IV"))
def test_solo_que_desce_por_igual_leva_o_radier_junto(modelo):
    """1 mm no solo e nas pontas: a laje desce 1 mm sem se deformar, com estaca fora do cruzamento da malha e a mola do solo por nó (BEL)."""
    from estructo.modelo.elementos import EstacaRadier
    projeto, ed = edificio(modelo, estacas=[EstacaRadier("E1", x=3.3, y=3.4, diametro=0.4, comprimento=8.0, mola_vertical=50000.0)])
    ed.pavimentos[0].lajes[0].base_elastica_kv, ed.pavimentos[0].lajes[0].base_elastica = 0.0, 5000.0
    [r] = mc.calcular(projeto, ed).rasas.radiers
    assert r.placa.solo == pytest.approx(np.full(len(r.nos), 5000.0), rel=1e-9) if modelo == "IV" else r.placa.solo.min() == pytest.approx(5000.0)
    assert r.placa.acomodar(np.full((1, len(r.nos)), 1e-3), np.full((1, 1), 1e-3))[0] == pytest.approx(1e-3, rel=5e-3)


def test_dois_radiers_um_no_outro():
    """Cada um recebe só o que o outro causa. Sem placa, o radier acompanha o solo."""
    campos = []
    for k, (x0, pressao) in enumerate(((0.0, 100.0), (8.0, 200.0))):
        fonte, nos, _areas = fonte_retangular(lambda u, v, p=pressao: p + 0.0 * u)
        base = replace(fonte.base, x=fonte.base.x + x0)
        fonte.base, nos = base, nos + (x0, 0.0)
        borda = tuple((base.x + sx * 3.0, base.y + sy * 2.0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)))
        campos.append(fundacoes_rasas.CampoRadier(f"r{k}", f"R{k}", "f", -0.6, (borda,), nos, {"C": np.full(len(nos), pressao / 15000.0)},
                                                  ((f"p{k}", f"P{k}", base.x, base.y),), ((),), fonte))
    m = mc.ModeloConjunto((), [], [cm.CombinacaoAnalise("C", cb.CARACTERISTICA, (("PP", 1.0),))], {"portico": {}}, 0, [])
    m.rasas = fundacoes_rasas.Rasas(radiers=campos)
    b = recalque(ba.calcular(m))
    for eu, outro, pressao in ((0, 1, 100.0), (1, 0, 200.0)):
        r = campos[eu]
        no = r.nos[r.mais_perto(r.pilares[0][2:])]
        assert b[f"P{eu}"] == pytest.approx(pressao / 15000.0 + float(campos[outro].fonte.causado(["C"], [no])[0, 0]), rel=1e-9)
        assert b[f"P{eu}"] > pressao / 15000.0


# --- avisos ---------------------------------------------------------------------------------------------------------------
def test_sem_o_solo_do_radier_fica_o_aviso():
    from estructo import avisos as av
    projeto, ed = edificio("IV")
    m = mc.calcular(projeto, ed)
    assert not [a for a in av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos() if a.codigo == "REC-05"]
    m.rasas.radiers = [replace(m.rasas.radiers[0], fonte=None, motivo="a sondagem acaba acima dele")]
    m._guardados.clear()
    [a] = [a for a in av.montar_central(projeto, ed, {av.RECALQUES: m}, modelo=False).avisos() if a.codigo == "REC-05"]
    assert a.elemento_id == m.rasas.radiers[0].id and "a sondagem acaba acima dele" in a.mensagem
    b = ba.calcular(m, "CAR1")                                       # o que o radier recebe continua na conta
    assert recalque(b)["P3"] > m.rasas.radiers[0].recalques["CAR1"][m.rasas.radiers[0].mais_perto((6.0, 1.0))]
    m.rasas.apoios = []
    m._guardados.clear()
    assert not ba.radiers_sem_interacao(m)


def test_laje_que_nao_fecha_acompanha_o_solo_com_aviso(monkeypatch):
    projeto, ed = edificio("IV")
    m = mc.calcular(projeto, ed)

    def falha(*_a):
        raise ValueError("mecanismo")
    monkeypatch.setattr(radier_vizinhas.Placa, "acomodar", falha)
    [(ident, texto)] = ba.radiers_sem_interacao(m)
    assert ident == m.rasas.radiers[0].id and "sem a rigidez" in texto and "mecanismo" in texto
    x = ba._Recalques(m, [("CAR1", m.modelos[0])])
    [r] = m.rasas.radiers
    assert x.nos_radiers[0][0] - r.recalques["CAR1"] == pytest.approx(bases.bacia(x.bases, x.solos, x.das_bases, r.nos, r.cota)[0])
