"""D-2499 (24/12/2026): a armadura de flexão da sapata com o momento a 10 kN por tf e fck e fyk a 9,80665 (D-2430), como o
DIMSAP.LST do TQS (23 sapatas da obra-padrão e do modelo de geometria; as listagens ficam fora do repositório).

Oráculo 1, Md,mín (NBR 6118:2023, 17.3.5.2.1), S1 em x: base b = 1,60 m com 0,25 m de rodapé e rampa até a plataforma de
0,40 + 2·0,05 = 0,50 m, h = 0,60 m. O momento da fissuração da seção, 0,8·W0·fctk,sup, dá 230,0 kN·m com fck = 30 MPa; o TQS
lista «23.00 tf.m»: a unidade da listagem vale 10 kN·m, não 9,80665.

Oráculo 2, As,calc da S6 da geometria em x (listagem: Msd 33,05, As,calc 14,60 cm²): base 1,80 m, plataforma 0,60 + 0,10 =
0,70 m, h = 0,60 m, d = 0,555 m (cobrimento 4 cm + 1,5·ø10 = camada interna); fcd = 29,42/1,4, fyd = 490,33/1,15. Bloco
retangular (17.2.2) na largura da rampa: com 330,5 kN·m, 14,57 cm²; com 33,05·9,80665 = 324,1 kN·m, 14,28 cm².
"""
import copy
from types import SimpleNamespace

import pytest

from estructo.fundacoes.sapatas import processamento as psp
from estructo.fundacoes.sapatas.sapatacalc import analysis as an
from estructo.fundacoes.sapatas.sapatacalc import project as pj

FCD = 300 / 1.4 * 98.0665            # kN/m²
FYD = 5000 / 1.15 * 98.0665


def _largura(y, base, topo, h=0.60, h0=0.25):
    return base if y <= h0 else base + (topo - base) * (y - h0) / (h - h0)


def _fatias(base, topo, a, b, n=4000):
    dy = (b - a) / n
    return [(a + (i + 0.5) * dy, _largura(a + (i + 0.5) * dy, base, topo) * dy) for i in range(n)]


def _as_a_mao(md, base, topo, d, h=0.60):
    lo, hi = 0.0, 0.3
    for _ in range(40):
        y = (lo + hi) / 2
        f = [(h - u, 0.85 * FCD * da) for u, da in _fatias(base, topo, h - y, h, 200)]
        lo, hi = (y, hi) if sum(x * (d - s) for s, x in f) < md else (lo, y)
    return 1e4 * sum(x for _s, x in f) / FYD


def test_md_min_listado_vale_10_kn_por_tf():
    f = _fatias(1.60, 0.50, 0.0, 0.60)
    area = sum(a for _y, a in f)
    yc = sum(y * a for y, a in f) / area
    inercia = sum((y - yc) ** 2 * a for y, a in f)
    md_min = 0.8 * inercia / yc * 1.3 * 0.3 * 30 ** (2 / 3) * 1000
    assert area * 1e4 == pytest.approx(7675, abs=1)            # «Area,sec» da listagem
    assert md_min == pytest.approx(230.0, abs=0.05)            # listado 23,00
    assert abs(md_min / 9.80665 - 23.00) > 0.4


def test_as_calc_da_listagem_pede_o_momento_a_10_kn():
    assert _as_a_mao(330.5, 1.80, 0.70, 0.555) == pytest.approx(14.60, rel=0.004)
    assert _as_a_mao(33.05 * 9.80665, 1.80, 0.70, 0.555) < 14.60 * 0.98


def _malha_x(**opcoes):
    """(As de flexão em cm², Md em kN·m) da malha inferior em x no motor (sapata trapezoidal do SapataCalc)."""
    p = pj.example("Trapezoidal")
    p["footing"]["depth"] = None
    p["settlement"] = p["bearing"] = None
    p["footing"].update(opcoes)
    r = next(r for r in an.analyze(copy.deepcopy(p))["results"] if r["nature"] == "De cálculo")
    ai = r["design"]["armaduras"]["inferior_x"]
    return ai["calc"], ai["Md"]


def test_no_motor_a_area_sobe_e_o_momento_listado_nao_muda():
    (sem, m0), (com, m1) = _malha_x(), _malha_x(momento_10kn_tf=True)
    assert m1 == pytest.approx(m0, rel=1e-12)
    # As cresce um pouco mais que o momento (o braço encurta)
    assert 1.0197 < com / sem < 1.0215


def test_criterio_ligado_por_padrao():
    from estructo.criterios import POR_CHAVE
    from estructo.modelo import Criterio
    d = POR_CHAVE["sapatas_momento_10kn_tf_tqs"]
    assert d.padrao is True and d.tipo == "sim/não"
    ed = SimpleNamespace(id="E", norma="NBR 6118:2023")
    assert psp.escolhas_tqs(SimpleNamespace(criterios=()), ed)[4] is True
    desl = SimpleNamespace(criterios=(Criterio("sapatas_momento_10kn_tf_tqs", False),))
    assert psp.escolhas_tqs(desl, ed)[4] is False
