"""MET.34d: o recorte no encontro com o perfil curvo (D-3466). O arco é o de `test_ligacoes_do_curvo_as4f`: corda de 5 m em Y e flecha de 0,50 m, com
raio de 6,5 m no eixo e o centro a 6 m abaixo da corda, em (y, z) = (2,5; −1,0). As contas são de círculo e de toro, feitas aqui, sem o programa."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_boca_de_lobo_met34b import GRANDE, PEQUENO, RI, RO
from test_boca_de_lobo_met34b import R as RAIO_DO_TUBO

from estructo.aco import fabricacao as fb
from estructo.aco import gabarito_tubo as gt
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from tests.test_ligacoes_do_curvo_as4f import (  # noqa: F401
    ALTO,
    FACE,
    R,
    _no_circulo,
    _vertices,
    g,
)
from tests.test_macros_de_ligacao_met28 import fazer
from tests.test_vistas_de_trabalho_met20c import W


def reta(g, nome, a, b, perfil=PEQUENO, **campos):  # noqa: F811
    x = bm.BarraMetalica(nome, inicio=a, fim=b, perfil=perfil, funcao="Barra", **campos)
    g.e.barras_metalicas.append(x)
    return x


def ao_eixo(v):
    """mm, de cada ponto ao eixo do tubo curvo: a distância à circunferência."""
    return 1000 * np.hypot(v[:, 0], np.hypot(v[:, 1] - 2.5, v[:, 2] - ALTO) - R)


@pytest.mark.parametrize("y, de_baixo", [(2.5, True), (2.5, False), (1.0, True), (1.0, False), (4.2, True)])
def test_boca_de_lobo_no_tubo_curvo(g, y, de_baixo):  # noqa: F811
    """O montante a prumo no arco de tubo, por dentro e por fora da curva, também onde ele já desce: a ponta encosta no toro sem entrar nele."""
    g.arco.perfil = GRANDE
    z = _no_circulo(y)[0]
    m = reta(g, "M1", (0.0, y, z), (0.0, y, z - 2.0 if de_baixo else z + 2.0))
    [x] = fazer(g, lgm.ENCONTRO, m, g.arco)
    assert len(x.bocas) == 1 and not x.problema
    _s, v = _vertices(g, m)
    ponta = v[np.abs(v[:, 2] - z) < 1.0]
    assert len(ponta) >= 48
    # em cada geratriz, a aresta de fora da parede e a de dentro: a que chega primeiro encosta
    dentro = np.column_stack([ponta[:, 0] * RI / RO, y + (ponta[:, 1] - y) * RI / RO, ponta[:, 2]])
    folga = np.minimum(ao_eixo(ponta), ao_eixo(dentro)) - RAIO_DO_TUBO
    # o toro se afasta da reta RO² / 2R na beirada do tubo: 0,15 mm, e o dobro no lado de dentro da curva, que recua isso (mais com o corte inclinado)
    assert folga.min() > -0.01 and folga.max() < 2.6 * RO ** 2 / (2000 * R)
    # a fábrica recebe o tubo com a boca e o gabarito dela
    c = next(p for q in fb.fabricacao(g.e).barras for p in q.pecas if p.elemento_id == m.id)
    assert len(gt.do_conjunto(c)) == 1


@pytest.mark.parametrize("y", [2.5, 1.0])
def test_montante_em_pe_na_mesa_de_cima_da_viga_curva(g, y):  # noqa: F811
    """O plano do corte toca a mesa de cima, de raio R + h/2, onde o eixo do montante chega nela."""
    r = R + 0.155
    z, tan = _no_circulo(y, r)
    m = reta(g, "M1", (0.0, y, z + 2.0), (0.0, y, z - 0.155), "W 200 × 26,6")
    [x] = fazer(g, lgm.ENCONTRO, m, g.arco)
    assert not x.bocas and not x.problema
    _s, v = _vertices(g, m)
    ponta = v[v[:, 2] < z + 0.5]
    assert ponta[:, 2] == pytest.approx(z + tan * (ponta[:, 1] - y), abs=1e-5)
    assert (np.hypot(ponta[:, 1] - 2.5, ponta[:, 2] - ALTO) >= r - 1e-6).all()


def test_por_dentro_da_curva_as_beiradas_nao_entram_na_mesa(g):  # noqa: F811
    r = R - 0.155
    z = ALTO + r
    m = reta(g, "M1", (0.0, 2.5, 3.0), (0.0, 2.5, z + 0.155), "W 200 × 26,6")
    fazer(g, lgm.ENCONTRO, m, g.arco)
    _s, v = _vertices(g, m)
    ponta = v[v[:, 2] > z - 0.5]
    longe = np.hypot(ponta[:, 1] - 2.5, ponta[:, 2] - ALTO)
    assert longe.max() == pytest.approx(r, abs=1e-4)          # a quina encosta e o meio recua meia largura² / 2R


def test_ponta_do_arco_na_face_do_pilar_como_na_viga_soldada(g):  # noqa: F811
    """O corte plano é o mesmo da ligação soldada, conferido em `test_ligacoes_do_curvo_as4f`."""
    p4 = g.e.pilares[3]
    fazer(g, lgm.ENCONTRO, g.arco, g.p1)
    fazer(g, lgm.ENCONTRO, g.arco, p4)
    _s, v = _vertices(g)
    assert v[:, 1].min() == pytest.approx(FACE, abs=1e-6) and v[:, 1].max() == pytest.approx(5.0 - FACE, abs=1e-6)
    pontas = v[np.abs(v[:, 1] - FACE) < 1e-6]
    assert pontas[:, 2].max() == pytest.approx(_no_circulo(FACE, R + 0.155)[0], abs=1e-6)
    assert pontas[:, 2].min() == pytest.approx(_no_circulo(FACE, R - 0.155)[0], abs=1e-6)
    c = next(p for q in fb.fabricacao(g.e).barras for p in q.pecas if p.elemento_id == g.arco.id)
    assert not c.eixo_a_eixo
    mais_longa = max(1000 * r * 2 * math.asin((2.5 - FACE) / r) * R / r for r in (R - 0.155, R + 0.155))
    assert 1000 * R * 2 * math.asin((2.5 - FACE) / R) <= c.comprimento <= mais_longa + 1.0


def test_ponta_do_arco_para_antes_das_mesas_da_viga(g):  # noqa: F811
    """A viga corre em X no fim do arco: sem recorte nas mesas, o perfil curvo para na beirada delas."""
    viga = reta(g, "B9", (-3.0, 5.0, 5.0), (3.0, 5.0, 5.0), "W 410 × 60,0")
    [x] = fazer(g, lgm.ENCONTRO, g.arco, viga)
    meia_mesa = pf.perfil("W 410 × 60,0").b / 2000
    _s, v = _vertices(g)
    assert v[:, 1].max() == pytest.approx(5.0 - meia_mesa, abs=1e-5) and not x.recortes
    with pytest.raises(lgm.LigacaoInvalida, match="D-3466"):
        gl.gerar(g.e, replace(x, parametros={**x.parametros, "onde": lgm.NA_FACE}))


def test_ponta_do_tubo_curvo_sai_plana_e_avisa(g):  # noqa: F811
    g.arco.perfil = PEQUENO
    viga = reta(g, "B9", (-3.0, 5.0, 5.0), (3.0, 5.0, 5.0), GRANDE)
    [x] = fazer(g, lgm.ENCONTRO, g.arco, viga)
    assert not x.bocas and any("sai plana" in a for a in gl.gerar(g.e, x).avisos)


def test_recusas(g):  # noqa: F811
    b = reta(g, "B9", (0.0, 5.0, 5.0), (0.0, 8.0, 5.0), W)
    with pytest.raises(lgm.LigacaoInvalida, match="meia esquadria"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.ENCONTRO, pecas=[b.id, g.arco.id], parametros={"forma": lgm.MEIA_ESQUADRIA}))
    # raio de 1,25 m: na meia altura de 206 mm o arco se afasta 17 mm da reta
    c = reta(g, "VC3", (10.0, 0.0, 5.0), (10.0, 2.0, 5.0), W, flecha=0.5)
    m = reta(g, "M2", (10.0, 1.0, 8.0), (10.0, 1.0, 5.5), "W 410 × 60,0", angulo=math.pi / 2)
    with pytest.raises(lgm.LigacaoInvalida, match="D-3466"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.ENCONTRO, pecas=[m.id, c.id], parametros={}))
    # além da ponta do arco não há perfil: a tangente dele não conta
    fora = reta(g, "M3", (0.0, 5.6, 2.0), (0.0, 5.6, 4.7))
    with pytest.raises(lgm.LigacaoInvalida, match="nenhuma ponta"):
        gl.gerar(g.e, lgm.LigacaoMetalica(tipo=lgm.ENCONTRO, pecas=[fora.id, g.arco.id]))
