"""P.4e3c2: recomendações da D-386 adotadas no detalhe do muro (fora do modo do MuroCalc).

Oráculo à mão no exemplo `lint` do P.6c3 (H = 4,45; t = 0,25; h = 0,25; B = 2,80; a = 0,70; c = 3 cm; aterro Ø16
c/12,5, face livre Ø8 c/20, U de baixo Ø16 c/15, de cima Ø12,5 c/10, distribuição Ø8 c/15, dente Ø10 c/15, 10 m).
Raios pelo eixo r = D/2 + Ø/2 (Tab. 9.1: 5Ø; Tab. 9.2 no estribo: 3Ø): Ø16 0,048; Ø12,5 0,0375; Ø8 0,024; Ø10 0,020.
a_h = máx(2 cm; Ø; 1,2·19 mm) = 0,0228 (NBR 6118:2023 18.3.2.2). Folga de 1 mm além da tangência com os arcos.
"""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import muro as am
from estructo.aplicacoes import muro_desenho as md
from estructo.colisao import colocacao as co
from tests.test_colisao_muro import _acusados
from tests.test_muro_p6c3 import _dados


def _novo(**k):
    return _dados(compativel_murocalc=False, **k)


def _pos(d, L=10.0):
    return {p.papel: p for p in am.detalhar_trecho(d, L).posicoes}


def test_distribuicao_fora_das_dobras():
    p = _pos(_novo())
    # fuste: dobra do aterro y = 4,45 − 0,03 − 0,008 = 4,412, arco de 4,364 para cima; dobra da face livre (item 2) em
    # 4,412 − 0,012 − 0,0228 = 4,3772, arco de 4,3532; linha de cima em 4,3532 − 0,001 = 4,3522;
    # ⌊(4,3522 − 0,25)/0,15⌋ + 1 = 28 linhas
    ys = [y for _x, y in p["dist_fuste_livre"].linhas]
    assert ys[0] == pytest.approx(4.3522) and len(ys) == 28
    # base: depois das dobras dos U, máx(0,0625; 0,03 + 0,008 + 0,048; 0,03 + 0,016 + 0,00625 + 0,0375) + 0,001 =
    # 0,09075; ⌊(2,80 − 0,1815)/0,15⌋ + 1 = 18
    xs = [x for x, _y in p["dist_base_inferior"].linhas]
    assert xs[0] == pytest.approx(0.09075) and len(xs) == 18
    # dente: acima das dobras do fundo do estribo, −0,40 + 0,03 + 0,005 + 0,015 + 0,005 + 0,001 = −0,344;
    # ⌊(−0,034 + 0,344)/0,15⌋ + 1 = 3 por face
    yd = sorted({y for _x, y in p["dist_dente"].linhas})
    assert yd[0] == pytest.approx(-0.344) and len(yd) == 3


def test_dobra_do_topo_da_face_livre_para_antes_da_do_aterro():
    n3 = _pos(_novo())["fuste_livre"]
    # ponta no início do arco da dobra do aterro: 0,912 − 0,048 = 0,864; a dobra a_h abaixo: 4,3772
    assert n3.perfil[0] == pytest.approx([0.864, 4.3772])
    assert n3.perfil[1] == pytest.approx([0.734, 4.3772])


def test_cobrimento_na_normal_da_face_inclinada():
    """Fuste trapezoidal (t topo 0,20): inclinação 0,05/4,20; recuo horizontal (c + Ø/2)·√(1 + i²)."""
    k = math.hypot(1.0, 0.05 / 4.20)
    n1 = _pos(_novo(espessura_topo=0.20))["fuste_terra_longa"]
    assert n1.perfil[-1] == pytest.approx([0.95 - 0.038 * k, 0.25])
    assert _pos(_dados(espessura_topo=0.20))["fuste_terra_longa"].perfil[-1] == pytest.approx([0.912, 0.25])


def _zonas(phi, ah=0.0228, fd=0.008):
    """Zonas proibidas refeitas aqui (docstring de `_defasar_da_base`): U de cima Ø12,5 c/10 a partir de 0,03625,
    (Ø + 12,5)/2 + Ø; U de baixo Ø16 c/15 a partir de 0,038, √((a_h + (Ø + 16)/2)² − (8 + (16 + Ø)/2)²) + Ø."""
    r_s = (phi + 0.0125) / 2 + phi
    r_i = math.sqrt((ah + (phi + 0.016) / 2) ** 2 - (fd + (0.016 + phi) / 2) ** 2) + phi
    return [(0.03625 + 0.10 * k, r_s) for k in range(100)] + [(0.038 + 0.15 * k, r_i) for k in range(67)]


def _presas(ts, zonas):
    return sum(any(abs(t - o) < r - 1e-9 for o, r in zonas) for t in ts)


@pytest.mark.parametrize("papel,phi,s,n,nome", [("fuste_livre", 0.008, 0.20, 50, "face livre"),
                                                ("fuste_terra_longa", 0.016, 0.125, 80, "face do aterro")])
def test_familia_das_verticais_defasada_inteira(papel, phi, s, n, nome):
    """A família anda δ ∈ [0; sobra] (sobra = 10 − 2·(0,03 + Ø/2) − (n − 1)·s) para o menor δ com mais estações fora
    das zonas; espaçamento e quantidade do c/s mantidos; as que ficam presas vão para o aviso. A busca é refeita aqui
    de mm em mm sobre as zonas recalculadas."""
    det = am.detalhar_trecho(_novo(), 10.0)
    ts = next(p for p in det.posicoes if p.papel == papel).estacoes
    e = 0.03 + phi / 2
    base = [e + k * s for k in range(n)]
    sobra = 10.0 - 2 * e - (n - 1) * s
    zonas = _zonas(phi)
    melhor = min(range(int(sobra * 1000 + 1e-9) + 1), key=lambda k: (_presas([t + k / 1000 for t in base], zonas), k))
    assert len(ts) == n and all(abs((b - a) - s) < 1e-9 for a, b in zip(ts, ts[1:]))
    assert ts[0] == pytest.approx(e + melhor / 1000)
    presas = _presas(ts, zonas)
    assert presas > 0 and any(f"fuste {nome}: {presas} estação" in a for a in det.avisos)


def test_no_3d_sobram_so_as_estacoes_no_plano_dos_u():
    """Com as regras adotadas, o detector só acusa as verticais (e os pés) que ficaram no plano dos U, as avisadas."""
    assert _acusados(co.do_documento(md.documento(_novo(), 0))) == {
        ("C1", ("N2", "N6")), ("C2", ("N2", "N5")), ("C2", ("N4", "N5"))}


def test_modo_murocalc_gravado_so_quando_ligado():
    assert "compativel_murocalc" not in am.para_dict(_novo())
    dd = am.para_dict(_dados())
    assert dd["compativel_murocalc"] is True and am.de_dict(dd).compativel_murocalc is True
    assert am.de_dict(am.para_dict(_novo())).compativel_murocalc is False
    assert replace(_dados(), compativel_murocalc=False) == _novo()
