"""D-2558 (VI.11e3h): cargas e rigidez das barras da nervurada unidirecional com furo ou capitel × FOR0003M.GRE do TQS V26
(`python -m tools.obra_padrao_lajes_tqs --uni-furo`, Piso 1, processado do zero no TQS).

Oráculo: o peso próprio (tf/m, 3 casas) de cada trecho no .GRE e as seções dele: as do capitel com a inércia à flexão
gravada (2,812e-4 m⁴ no b 0,20, que é b·h³/12 ÷ 1,6) e a torção ÷ 6.
"""
import pytest

from estructo.modelo import Criterio
from estructo.modelo.elementos import Abertura
from tools.bench.linhas_secoes_grelha_tqs import _do_estructo, trechos
from tools.obra_padrao_lajes_tqs import projeto_lajes

TF = 9.80665
# laje: [(barras em, coordenada, de, até, tf/m)]
PP_GRE = {
    "L2": [("x", .2375, 5, 10, .287), ("x", 1.9, 6.335, 8.735, .454), ("x", 3.1, 6.335, 8.735, .454),
           ("x", 4.7625, 5, 10, .287), ("y", 5.735, 0, 5, .110), ("y", 6.335, 0, 5, .095), ("y", 6.935, 0, 5, .095),
           ("y", 7.0975, 1.9, 3.1, .100), ("y", 7.535, 0, 1.9, .089), ("y", 7.535, 3.1, 5, .089),
           ("y", 7.9375, 1.9, 3.1, .134), ("y", 8.135, 0, 5, .095), ("y", 9.335, 0, 5, .110)],
    "L5": [("x", 5.665, 5, 10, .108), ("x", 6.265, 5, 10, .088), ("x", 6.565, 6.8, 8.2, .232), ("x", 6.9625, 6.8, 8.2, .036),
           ("x", 7.465, 5, 6.8, .093), ("x", 8.0025, 6.8, 8.2, .002), ("x", 8.365, 6.8, 8.2, .232), ("y", 5.2375, 5, 9.875, .284),
           ("y", 6.8, 6.265, 8.665, .254), ("y", 7.1, 6.265, 6.9625, .097), ("y", 7.5, 6.265, 6.9625, .290),
           ("y", 7.9, 8.0025, 8.665, .097), ("y", 8.2, 6.265, 8.665, .254)],
    "L3": [("x", .665, 10, 15, .100), ("x", 3.665, 10, 15, .087), ("x", 3.965, 10, 11, .179), ("x", 4.265, 10, 11, .179),
           ("x", 4.265, 11, 15, .095), ("x", 4.565, 10, 11, .179), ("y", 10.2375, 3.725, 5, .414),
           ("y", 10.7, 3.665, 4.205, .477), ("y", 10.7, 4.205, 5, .414), ("y", 11.3, 3.665, 5, .464),
           ("y", 14.7625, 0, 5, .263)]}


def _grelha(furo_na_planta=False):
    from estructo.vigas import processamento as vp
    proj = projeto_lajes(uni_furo=True)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("peso_especifico_concreto_armado", 2.5 * TF, "edifício", ed.id))
    pav = ed.pavimentos[1]
    if furo_na_planta:                       # como o furo volta do TQS: abertura da planta, não furo da laje
        for laje in pav.lajes:
            for k, f in enumerate(laje.furos):
                pav.aberturas.append(Abertura(id=f"F{laje.nome}{k}", nome=f"F{laje.nome}", tipo="Furo em laje",
                                              laje_id=laje.id, contorno=[tuple(q) for q in f]))
            laje.furos = []
    s = vp.grelha_carregada(proj, ed, pav.id)
    assert s.erros == []
    return s, {x.id: x.nome for x in pav.lajes}


@pytest.fixture(scope="module")
def grelha():
    return _grelha()


def _barras(s, nomes, laje, d, c, de, ate):
    k = 0 if d == "x" else 1
    for b in s.barras:
        if b.tipo == "grelha_laje" and nomes[b.origem[0].elemento_id] == laje:
            p, q = ((n.x, n.y) for n in (s.no(b.no_i), s.no(b.no_j)))
            if abs(p[1 - k] - c) < 1e-3 and abs(q[1 - k] - c) < 1e-3 and de - 1e-3 <= min(p[k], q[k]) \
                    and max(p[k], q[k]) <= ate + 1e-3:
                yield b


@pytest.mark.parametrize("laje", PP_GRE)
def test_peso_proprio_de_cada_trecho_do_gre(grelha, laje):
    s, nomes = grelha
    pp = {}
    for c in s.cargas:
        if c.caso == "PP":
            pp[c.barra_id] = pp.get(c.barra_id, 0.0) - c.q[2] / TF
    for d, c, de, ate, valor in PP_GRE[laje]:
        barras = list(_barras(s, nomes, laje, d, c, de, ate))
        assert barras, (d, c)
        for b in barras:                     # meia unidade da 3.ª casa e 0,2 % da carga
            assert pp[b.id] == pytest.approx(valor, abs=0.0005 + 0.002 * valor), (d, c, de)


def test_rigidez_do_capitel_e_da_regiao_do_furo(grelha):
    s, nomes = grelha
    for b in _barras(s, nomes, "L3", "x", 3.965, 10, 11):
        assert 0.20 * 0.30 ** 3 / 12 * b.modificadores[0][1][1] == pytest.approx(2.812e-4, rel=1e-3)
        assert b.modificadores[0][1][3] == pytest.approx(1 / 6)
    for laje, d, c, de, ate in (("L3", "y", 11.3, 3.665, 5), ("L2", "x", 1.9, 6.335, 8.735)):
        for b in _barras(s, nomes, laje, d, c, de, ate):
            assert (b.modificadores[0][1][1], b.modificadores[0][1][3]) == pytest.approx((1.0, 0.01))


def test_furo_como_abertura_da_planta_da_a_mesma_malha(grelha):
    outra, _nomes = _grelha(furo_na_planta=True)
    for caixa in ((5, 10, 0, 5), (5, 10, 5, 10)):
        assert trechos(_do_estructo(outra, caixa)) == trechos(_do_estructo(grelha[0], caixa))
