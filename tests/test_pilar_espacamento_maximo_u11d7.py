"""U.11d7 (D-4539): espaçamento máximo entre eixos das barras do pilar como critério `pilares_espacamento_maximo`: 30 cm de fábrica, como o TQS,
e nunca mais que mín(2·bmín; 400 mm) da 18.4.2.2.

Caso à mão: 20 × 80 cm, c = 3 cm, φt 5, φ 12,5: os eixos dos cantos ficam a 3 + 0,5 + 0,625 = 4,125 cm das faces, 71,75 cm na face longa. Com
40 cm bastam 2 vãos de 35,9 (3 barras por face); com 30 cm são 3 vãos de 23,9 (4 barras); com 20 cm, 4 vãos de 17,9 (5 barras)."""
from __future__ import annotations

import math

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.modelo import Criterio
from estructo.pilares.arranjo_poligonal import catalogo_circular, catalogo_poligonal
from estructo.pilares.arranjos import ArranjoRetangular
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.opcoes import OpcoesPilar, opcoes_dos_criterios
from estructo.pilares.verificacao import verificar_arranjo
from tests.test_pilar_verificacao import por_item

KW = dict(cobrimento=0.03, estribo_mm=5.0)


def secao(barras, b, h):
    return SecaoConcreto.retangular(Concreto(30), b, h, barras)


def _eixos(ny, limite, h=0.80):
    barras = ArranjoRetangular(2, ny, 12.5).barras(0.20, h, **KW)
    s = secao(barras, b=0.20, h=h)
    return por_item(verificar_arranjo(s, [("C1", 500.0, 0.0, 0.0)], espacamento_maximo_mm=limite, **KW))["18.4.2.2 (eixos máx)"]


@pytest.mark.parametrize("limite, barras", [(400.0, 3), (300.0, 4), (200.0, 5)])
def test_barras_por_face_a_mao(limite, barras):
    assert _eixos(barras, limite).ok and not _eixos(barras - 1, limite).ok
    assert _eixos(barras, limite).valor == pytest.approx(717.5 / (barras - 1))
    assert _eixos(barras, limite).limite == limite


def test_nunca_passa_do_limite_da_norma():
    assert _eixos(3, 900.0).limite == 400.0                       # 2·200 = 400
    assert "400" in _eixos(3, 900.0).porque


def test_criterio_de_fabrica_e_o_do_tqs():
    o = opcoes_dos_criterios()
    assert o.espacamento_maximo_mm == pytest.approx(300.0) and o.kw_arranjo()["espacamento_maximo_mm"] == pytest.approx(300.0)
    assert opcoes_dos_criterios([Criterio("pilares_espacamento_maximo", 0.40)]).espacamento_maximo_mm == pytest.approx(400.0)


def _maior_passo(barras, face):
    ys = sorted(b.y for b in barras if abs(b.x - face) < 1e-6)
    return max(b - a for a, b in zip(ys, ys[1:]))


@pytest.mark.parametrize("limite, passo", [(400.0, 0.36), (300.0, 0.18), (50.0, 0.048)])
def test_busca_do_retangulo(limite, passo):
    """Carga baixa: manda o mínimo, 0,4 % · 1600 = 6,4 cm². Com 40 cm, 6 φ 12,5 = 7,36. Com 30
    cm são 8 barras ou mais: 8 φ 10 = 6,28 não chega, 10 φ 10 = 7,85 (5 por face, passo de 18) é mais leve que 8 φ 12,5 = 9,82.
    Com 5 cm, o menor do critério: 72/5 pede 15 vãos de 4,8 com φ 10, e sobram 3,8 cm livres (mínimo 1,2 · 19 mm = 2,3)."""
    r = calcular(DadosPilar(b=0.20, h=0.80, comprimento=2.8, le_x=2.8, le_y=2.8, fck=30.0, cobrimento=0.03, estribo_mm=5.0, n=500.0,
                            opcoes=OpcoesPilar(espacamento_maximo_mm=limite, folga_bitola_maior=0.0)))
    barras = r.escolha.secao.barras
    assert _maior_passo(barras, max(b.x for b in barras)) == pytest.approx(passo, abs=0.005)


def test_busca_do_circular_e_do_poligono():
    """Circular de 80 cm: r = 40 − 4,125 = 35,875 cm; a corda 2r·sen(π/n) ≤ 30 pede n ≥ π/asen(30/71,75) = 7,3 → 8 (com 40, 5,3 → 6)."""
    n = lambda lim: min(a.n_barras for a in catalogo_circular(0.80, bitolas=(12.5,), espacamento_maximo_mm=lim, **KW))      # noqa: E731
    assert n(400.0) == 6 and n(300.0) == math.ceil(math.pi / math.asin(300.0 / 717.5)) == 8
    s = secao([], b=0.25, h=1.50)
    for lim in (400.0, 300.0):
        cat = catalogo_poligonal(s, bitolas=(12.5,), espacamento_maximo_mm=lim, **KW)
        assert max(a.espacamento_mm for a in cat) == lim


def test_busca_do_u_respeita_o_criterio():
    for limite in (400.0, 300.0):
        r = calcular(DadosPilar(forma="U", b=1.60, h=1.60, esp_x=0.25, esp_y=0.25, comprimento=2.8, le_x=2.8, le_y=2.8, fck=30.0,
                                cobrimento=0.03, estribo_mm=5.0, n=1000.0, opcoes=OpcoesPilar(espacamento_maximo_mm=limite)))
        v = por_item(r.escolha.detalhamento)["18.4.2.2 (eixos máx)"]
        assert v.limite == limite and v.valor <= limite


@pytest.mark.parametrize("limite, texto", [(300.0, "mín(2·bmín; 300 mm)"), (275.5, "mín(2·bmín; 276 mm)")])
def test_memorial_escreve_o_limite_do_criterio(limite, texto):
    from estructo.pilares.memoria_pilar import _verificacao_arranjo
    a = ArranjoRetangular(2, 5, 12.5)
    sec = secao(a.barras(0.20, 0.80, **KW), 0.20, 0.80)
    v = por_item(verificar_arranjo(sec, [("Nd", 500.0, 0.0, 0.0)], espacamento_maximo_mm=limite, **KW))["18.4.2.2 (eixos máx)"]
    assert texto in _verificacao_arranjo(v).expressao


def test_faixa_do_criterio_de_5_a_40_cm():
    """Pedida pelo Eng. Rodrigo em 02/01/2027."""
    from estructo.criterios.catalogo.pilares import CRITERIOS
    d = next(x for x in CRITERIOS if x.chave == "pilares_espacamento_maximo")
    assert (d.minimo, d.padrao, d.maximo) == (0.05, 0.30, 0.40)
