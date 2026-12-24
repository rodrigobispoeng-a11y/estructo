"""GD.32 (24/12/2026): a cotagem automática e a montagem da folha de fôrmas mais rápidas, com o mesmo desenho.

Oráculos:
- a linha interna escolhida é a de maior nota entre TODAS as posições, contadas aqui uma a uma, sem descartar nenhuma (no
  empate, a menor posição), com títulos espalhados por sorteio fixo no pórtico de `test_cotagem_cadeias_ca1`;
- a caixa do desenho é a que o `ezdxf.bbox` mede com todas as entidades.
"""
import random

import ezdxf
import pytest
from shapely.geometry import LineString, Point, box

from estructo.desenho import cotagem_cadeias as cc
from estructo.desenho import planta_folha as plf
from tests.test_cotagem_cadeias_ca1 import M, figuras  # noqa: F401  (a planta de 10 × 6 m)


def _primeira_linha(sol, figs, titulos):
    """A posição da primeira linha que mede em x, com a nota de cada posição contada por inteiro."""
    pns, (uniao, interior) = cc.paineis(sol, figs, M)
    x0, _y0, x1, _y1 = uniao.bounds
    x0, x1 = x0 - 1.0, x1 + 1.0
    faixas = []
    for _p, (_a, y0, _b, y1) in pns:
        margem = max(cc.MARGEM_PAINEL * (y1 - y0), cc.MARGEM_PAINEL_MM * M)
        faixas.append((y0 + margem, y1 - margem, y0, y1))
    passo = cc.PASSO_CANDIDATO_MM * M
    posicoes = sorted({round(a + i * passo, 4) for a, b, *_ in faixas for i in range(int((b - a) / passo) + 1)})
    notas = []
    for y in posicoes:
        linha = LineString([(x0, y), (x1, y)])
        novos = [i for i, (a, b, *_r) in enumerate(faixas) if a - cc.TOL <= y <= b + cc.TOL
                 and pns[i][0].intersection(linha).length > cc.PAINEL_MINIMO_MM * M]
        if not novos:
            continue
        textos = sum(1 for t in titulos if t.buffer(3.0 * M).intersection(linha).length > 0)
        vaos = [(c1, c2) for c in cc._corridas(uniao, interior, 0, y, x0, x1, M) for c1, c2 in zip(c, c[1:])]
        dos_novos = [(a, b) for a, b in vaos if any(pns[i][0].contains(Point((a + b) / 2, y)) for i in novos)]
        if dos_novos:
            de, ate = min(a for a, _b in dos_novos) - 0.5, max(b for _a, b in dos_novos) + 0.5
            textos += 2 * sum(1 for a, b in vaos if a >= de and b <= ate
                              and any(cc._caixa_do_texto(a, b, y, 0, M).intersects(t) for t in titulos))
        desvio = sum(abs((y - faixas[i][2]) / (faixas[i][3] - faixas[i][2]) - cc.ALVO_PAINEL) for i in novos)
        notas.append((len(novos) - cc.PESO_TEXTO * textos, -desvio / len(novos), -y))
    return -max(notas)[2]


@pytest.mark.parametrize("semente", range(12))
def test_linha_escolhida_e_a_de_maior_nota_entre_todas(figuras, semente):  # noqa: F811
    sorteio = random.Random(semente)
    titulos = []
    for _ in range(sorteio.randint(1, 9)):
        x, y = sorteio.uniform(0.3, 8.5), sorteio.uniform(0.3, 5.4)
        titulos.append(box(x, y, x + sorteio.uniform(0.4, 1.8), y + sorteio.uniform(0.1, 0.6)))
    sol = cc.solidos(figuras)
    linhas = cc.cadeias_internas(sol, figuras, 0, 1, M, titulos)
    assert linhas[0][0] == _primeira_linha(sol, figuras, titulos)


def test_paineis_ja_feitos_dao_as_mesmas_cadeias(figuras):  # noqa: F811
    sol = cc.solidos(figuras)
    divisao = cc.paineis(sol, figuras, M)
    for k in (0, 1):
        assert cc.cadeias_internas(sol, figuras, k, 1 - k, M, divisao=divisao) == \
            cc.cadeias_internas(sol, figuras, k, 1 - k, M)
        assert cc.cadeias_dos_pilares(sol, figuras, k, 1 - k, M, {0.0}, divisao=divisao) == \
            cc.cadeias_dos_pilares(sol, figuras, k, 1 - k, M, {0.0})


def _desenhos():
    def so(nome):
        def por(msp):
            {"linha": lambda: msp.add_line((-3, 2, 1), (7, -5)),
             "polilinha": lambda: msp.add_lwpolyline([(0, 0), (12, 1), (4, 9)], close=True),
             "arco na polilinha": lambda: msp.add_lwpolyline([(0, 0, 1.0), (10, 0, 0), (10, 5, 0)], format="xyb"),
             "largura na polilinha": lambda: msp.add_lwpolyline([(0, 0), (10, 0)], dxfattribs={"const_width": 2}),
             "polilinha espelhada": lambda: msp.add_lwpolyline([(1, 0), (9, 3)], dxfattribs={"extrusion": (0, 0, -1)}),
             "polilinha de um ponto": lambda: msp.add_lwpolyline([(99, 99)]),
             "círculo": lambda: msp.add_circle((20, 20), 3),
             "texto": lambda: msp.add_text("P1", height=2).set_placement((-8, 4))}[nome]()
        return por
    nomes = ("linha", "polilinha", "arco na polilinha", "largura na polilinha", "polilinha espelhada",
             "polilinha de um ponto", "círculo", "texto")
    return nomes, so


@pytest.mark.parametrize("quais", [*((n,) for n in _desenhos()[0] if n != "polilinha de um ponto"), _desenhos()[0]])
def test_caixa_do_desenho_igual_a_do_ezdxf(quais):
    from estructo.desenho.caixa_ezdxf import bbox
    dxf = ezdxf.new()
    for nome in quais:
        _desenhos()[1](nome)(dxf.modelspace())
    e = bbox.extents(dxf.modelspace(), fast=True)
    caixa = plf._caixa_mm(dxf)
    assert caixa == (e.extmin.x, e.extmin.y, e.extmax.x, e.extmax.y)
    assert {type(v) for v in caixa} == {float}           # vai para o documento e para a folha gravada


def test_desenho_vazio_continua_recusado():
    with pytest.raises(ValueError, match="vazio"):
        plf._caixa_mm(ezdxf.new())
