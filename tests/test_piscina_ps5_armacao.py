"""PS.5a: posições de armadura da piscina (armacao.armar), conferidas por cálculo manual.

Piscina do `_edificio` padrão: vão interno 4,0 × 2,0 m, parede t = 20 cm do fundo ao topo na cota 1,20 m, laje de
fundo h = 25 cm com a face superior na cota 0 (sem aba): a laje vai de −2,20 a 2,20 em x (4,40 m) e de −1,20 a 1,20 em
y (2,40 m). Cobrimentos padrão: 4,5 cm (água) e 5,0 cm (solo: face externa e inferior, e a borda da laje).

ℓb à mão (NBR 6118:2023, 8.2.5, 9.3.2.1, 9.4.2.4), fck 30, CA-50, γc 1,4, γs 1,15:
  fctm = 0,3·30^(2/3) = 2,8965 MPa; fctd = 0,7·2,8965/1,4 = 1,44825 MPa
  boa: fbd = 2,25·1,0·1,0·1,44825 = 3,25856 MPa; má: × 0,7 = 2,28099 MPa; fyd = 500/1,15 = 434,783 MPa
  ℓb = (ø/4)·fyd/fbd ≥ 25ø  →  boa: 33,357·ø ;  má: 47,653·ø  (ø em mm, ℓb em mm)
"""
import math
import sys

import pytest

sys.path.insert(0, "tests")
from test_piscina_ps3_modelo import _edificio

from estructo.piscinas import armacao as ar
from estructo.piscinas import processamento as pp

FYD = 500 / 1.15
FCTD = 0.7 * 0.3 * 30 ** (2 / 3) / 1.4


def lb_mao(phi: float, boa: bool) -> int:
    fbd = 2.25 * (1.0 if boa else 0.7) * FCTD
    return math.ceil(max(phi / 4 * FYD / fbd, 25 * phi) / 10 - 1e-9)     # cm, para cima


@pytest.fixture(scope="module")
def calc():
    e, pav, pis = _edificio()
    return pp.calcular(None, e, pav, pis)


def test_lb_a_mao_confere_com_a_norma():
    assert lb_mao(10, True) == 34 and lb_mao(10, False) == 48      # 333,6 e 476,5 mm


def test_barras_do_fundo(calc):
    arm = ar.armar(calc)
    for direcao, ao_longo, transversal in (("a", 4.40, 2.40), ("b", 2.40, 4.40)):
        for rotulo in ("inferior", "superior"):
            face = next(a for a in calc.dimensionamento.armaduras
                        if (a.superficie, a.direcao, a.rotulo) == ("LF1", direcao, rotulo))
            pos = arm.posicao("LF1", direcao, rotulo)
            tr = next(t for t in pos.trechos if (t.superficie, t.direcao, t.rotulo) == ("LF1", direcao, rotulo))
            assert pos.diametro == face.barra.diametro and pos.forma == "U"
            # dobra = 25 − 4,5 − 5,0 = 15,5 → 16 cm; reto = vão − 2·5,0 cm
            assert pos.pernas == (16, round(ao_longo * 100 - 10), 16)
            assert tr.quantidade == math.floor((transversal - 0.10) / face.barra.espacamento + 1e-6) + 1


def test_barras_da_parede(calc):
    arm = ar.armar(calc)
    for a in calc.dimensionamento.armaduras:
        if not a.superficie.startswith("PA"):
            continue
        p = next(x for x in calc.entrada.paredes if x.nome == a.superficie)
        L = math.hypot(p.p1[0] - p.p0[0], p.p1[1] - p.p0[1])
        pos = arm.posicao(a.superficie, a.direcao, a.rotulo)
        tr = next(t for t in pos.trechos if (t.superficie, t.direcao, t.rotulo) == (a.superficie, a.direcao, a.rotulo))
        phi, s = a.barra.diametro, a.barra.espacamento
        if a.direcao == "b":
            # do fundo da laje + 5 cm (−0,20) ao topo − 4,5 cm (1,155): 135,5 → 136; gancho de face a face
            assert pos.forma == "gancho"
            assert pos.pernas == (lb_mao(phi, True), 136, 11)          # 20 − 4,5 − 5,0 = 10,5 → 11
            assert tr.quantidade == math.floor(L / s + 1e-6) + 1
        else:
            # de canto externo a canto externo: L + 0,20 − 2·5,0 cm; da face superior da laje (0) ao topo − 4,5 cm
            assert pos.forma == "U"
            reto = math.ceil(round((L + 0.20 - 0.10) * 100, 6))
            assert pos.pernas == (lb_mao(phi, False), reto, lb_mao(phi, False))
            assert tr.quantidade == math.floor((1.20 - 0.045) / s + 1e-6) + 1


def test_posicoes_iguais_somam(calc):
    arm = ar.armar(calc)
    assert sum(p.quantidade for p in arm.posicoes) == sum(t.quantidade for p in arm.posicoes for t in p.trechos)
    chaves = [(p.diametro, p.forma, p.pernas) for p in arm.posicoes]
    assert len(chaves) == len(set(chaves))
    assert [p.nome for p in arm.posicoes] == [f"N{i}" for i in range(1, len(arm.posicoes) + 1)]
    assert len({(t.superficie, t.direcao, t.rotulo) for p in arm.posicoes for t in p.trechos}) == \
        len(calc.dimensionamento.armaduras)
