"""MET.29n: o detalhe do nó de treliça com tubos, com o ponto de trabalho, o triângulo de inclinação e a ponta rasgada. Oráculos: contas à mão."""
from __future__ import annotations

import math
import re

import numpy as np
import pytest
from test_ligacao_metalica_desenho import _sobrepostos, resultado, textos

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ligacao_metalica_desenho as de


def _doc(perfil="TC 73,00 × 3,75", angulos=(45, -45), pilar="W 250 × 73,0", apoio=lt.MESA, passo=0.0):
    aco = "ASTM A36"
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", pilar, aco), apoio=apoio, diagonais=[lt.Diagonal(gd.barra(f"D{k}", perfil, aco), a, pecas=1) for k, a in enumerate(angulos)])
    p.casos, p.passo_chapa = {"ELU 1": (30.0,) * len(angulos)}, passo
    g = lt.montar(p)
    return p, g, de.documento(resultado(g), "LM1", de.perfis_dos(p))


@pytest.mark.parametrize("angulo, catetos", ((45, ("1000", "1000")), (30, ("1000", "577")), (60, ("577", "1000")), (-30, ("1000", "577"))))
def test_triangulo_de_inclinacao(angulo, catetos):
    """O cateto maior vale 1000 e o outro 1000·tan 30° = 577. O ângulo não é mais escrito."""
    t = textos(_doc(angulos=(angulo,))[2])
    assert all(t.count(c) >= catetos.count(c) for c in catetos) and not any("°" in x for x in t)


def test_barra_deitada_nao_leva_triangulo():
    assert "1000" not in textos(_doc(angulos=(0,))[2])


@pytest.mark.parametrize("perfil, larga", (("TC 73,00 × 3,75", 73.0), ("TR 100 × 50 × 3,00", 50.0)))
def test_ponta_do_tubo(perfil, larga):
    """O rasgo é a chapa de 8 mm mais 3 mm; a vista mostra o tubo pelo lado em que o rasgo aparece: no retangular, a face de 50."""
    p, g, doc = _doc(perfil)
    t = textos(doc)
    assert p.t_chapa == 8 and "PONTA: D0 e D1" in t and f"rasgo de 11 x {g.tubos[0].rasgo:.0f} mm" in t
    assert de._largura_do_tubo(g, g.tubos[0]) == pytest.approx(larga) and "11" in t and f"{larga:.0f}" in t


def test_ponto_de_trabalho_na_chapa_solta():
    """O pilar W 250 × 73 tem 253 mm: o encontro dos eixos fica 126,5 mm antes da borda soldada, e cada tubo começa sobre o eixo que passa por ele."""
    _, g, doc = _doc()
    f = de.folha(g, next(p for p in g.pecas if p.nome == lt.CHAPA_DE_NO))
    assert f.pt[0] == pytest.approx(-0.1265, abs=1e-5) and len(f.tubos) == 2
    for (x, y), d, solda, larg in f.tubos:
        assert abs((x - f.pt[0]) * d[1] - (y - f.pt[1]) * d[0]) < 1e-6 and (x - f.pt[0]) * d[0] + (y - f.pt[1]) * d[1] > 0
        assert abs(d[1]) == pytest.approx(math.sin(math.radians(45))) and larg == pytest.approx(0.073, abs=1e-4)
        assert solda == pytest.approx(g.tubos[0].rasgo / 1000 - 0.010)        # o rasgo passa 10 mm da chapa
    t = textos(doc)
    assert "PT" in t and t.count("126,5") == 2 and any(x.startswith("PT: ponto de trabalho") for x in t)


def test_corte_mostra_o_tubo_redondo():
    """No corte o tubo é um anel: as cotas dão o diâmetro, e não a largura de um polígono."""
    assert "ø 73" in textos(_doc()[2])


@pytest.mark.parametrize("perfil", ("TC 48,30 × 3,00", "TR 100 × 50 × 3,00"))
@pytest.mark.parametrize("pilar", ("W 250 × 73,0", "TQ 100 × 4,75"))
@pytest.mark.parametrize("angulos", ((45, -45), (45, 0, -45), (30,), (60, -30), (-45,), (0,)))
def test_nenhum_numero_sobre_outro(perfil, pilar, angulos):
    assert not _sobrepostos(_doc(perfil, angulos, pilar)[2]) and not _sobrepostos(_doc(perfil, angulos, pilar, passo=5.0)[2])


@pytest.mark.parametrize("angulos", ((0,), (30,), (45, -45), (60, 0, -60)))
def test_nenhum_numero_sobre_outro_na_alma(angulos):
    """Na alma o ponto de trabalho fica a poucos centímetros do tubo, e o número dele não cabe na cota."""
    assert not _sobrepostos(_doc("TC 48,30 × 3,00", angulos, apoio=lt.ALMA)[2])


@pytest.mark.parametrize("angulos", ((70, -70), (75, -20), (-60,)))
def test_triangulo_longe_da_ruptura(angulos):
    """Os números do triângulo não caem sobre nenhum traço do desenho da barra."""
    from shapely.geometry import LineString
    m, doc = de.ESCALA / 100, _doc("TC 48,30 × 3,00", angulos)[2]
    rupturas = [LineString(np.array(o.primitiva.pontos) / m) for o in doc.objetos if o.anotacao is None and len(o.primitiva.pontos) == 6]
    numeros = [o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto" and re.fullmatch(r"1000|577|364|268", o.anotacao.texto)]
    assert rupturas and len(numeros) == 2 * len(angulos)
    for a in numeros:
        c, h, g = np.array(a.pontos[0]) / m, a.altura_texto / 10, a.angulo
        u, n = np.array([math.cos(g), math.sin(g)]), np.array([-math.sin(g), math.cos(g)])
        caixa = LineString([c + n * h / 2, c + n * h / 2 + u * de.largura(a.texto, h)]).buffer(h / 2, cap_style="flat")
        assert not any(caixa.intersects(z) for z in rupturas)
