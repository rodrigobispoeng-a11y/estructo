"""MET.21n (D-3078): telhado de uma água e paredes pelas figuras das Tabelas 8 e 6 da NBR 6123:2023.

Oráculos: as linhas das tabelas e as cotas das figuras, lidas no PDF da norma, e área × pressão à mão."""
import math

import pytest

from estructo.analitico import vento_cobertura as vcb
from estructo.cargas import vento_cobertura as vc
from estructo.cargas import vento_paredes as vp
from tests import test_vento_cobertura_met21c2 as base

T10 = math.tan(math.radians(10))


def uma_agua(monkeypatch, h=5.0, tan=T10, beiral=0.0, comprimento=20.0, desce=False):
    """Paredes a 10 m; sobe com y, ou desce."""
    monkeypatch.setattr(base, "H", h)
    cota = (lambda y: h + (10.0 - y) * tan) if desce else (lambda y: h + y * tan)
    p, e = base.galpao(cotas_z=cota, beiral=beiral)
    k = comprimento / 20.0
    for b in e.barras_metalicas:
        b.inicio, b.fim = ((x * k, y, cota(y)) for x, y, _z in (b.inicio, b.fim))
    for q in e.pilares:
        q.x *= k
    for v in e.pavimentos[1].vigas:
        v.pontos = [(x * k, y) for x, y in v.pontos]
    return p, e


@pytest.mark.parametrize("theta, alto, baixo", [
    (5, (-2.0, -1.5), (-2.0, -1.5)), (15, (-1.8, -0.9), (-1.8, -1.4)), (25, (-1.8, -0.7), (-0.9, -0.9)), (30, (-1.8, -0.5), (-0.5, -0.5)),
    (0, (-2.0, -2.0), (-2.0, -2.0)), (2.5, (-2.0, -1.75), (-2.0, -1.75)), (12.5, (-1.9, -1.2), (-1.9, -1.45))])
def test_cpe_medio_da_tabela_8(theta, alto, baixo):
    """H1 e H2 no beiral alto, L1 e L2 no baixo; He e Le, −2,0 em toda inclinação."""
    for lado, esperado in ((True, alto), (False, baixo)):
        assert vc.cpes_locais(vc.UMA_AGUA, theta, 0.5, lado) == pytest.approx((-2.0, *esperado, None))


def test_ce_abaixo_de_5_graus():
    """Nota 2: em 0° vale a Tabela 7. h/b = 1: 0° dá −0,6 a sotavento e −1,0/−0,6 ao longo; 5° dá −0,5 e −1,0/−0,5. Em 2,5°, −0,55 no que piora; onde a
    linha de 5° é mais nociva (−1,0 a barlavento, contra −0,8) fica ela. h/b = 0,5: em 0° nada é pior que a linha de 5°."""
    for alto in (True, False):                                                          # de onde vem o vento
        assert vc.transversal(vc.UMA_AGUA, 2.5, 1.0, True, alto) == pytest.approx(-1.0)
        assert vc.transversal(vc.UMA_AGUA, 2.5, 1.0, False, not alto) == pytest.approx(-0.55)
        assert vc.transversal(vc.UMA_AGUA, 2.5, 0.5, False, not alto) == pytest.approx(-0.5)
    assert [ce for _x, ce in vc.longitudinal(vc.UMA_AGUA, 2.5, 20, 10, 10)] == pytest.approx([-1.0, -0.55, -0.2])


@pytest.mark.parametrize("desce", [False, True])
def test_zonas_dos_dois_beirais(monkeypatch, desce):
    """30 × 10 m, 20°, h = 5 m: x = b = 10 m e y = 1,5 m. Vento ao longo da cumeeira pela ponta t = 0: −0,9 até b/2 = 5 m, −0,5 até a/2 = 15 m e −0,2
    depois (a/b = 3)."""
    _p, e = uma_agua(monkeypatch, tan=math.tan(math.radians(20)), comprimento=30.0, desce=desce)
    (c,), _ = vcb.coberturas(e)
    assert c.forma == vc.UMA_AGUA and c.x == pytest.approx(10.0) and vcb.faixa_local(c) == pytest.approx(1.5)
    for y, h1, h2 in ((0.0, -1.8, -1.4), (10.0, -1.8, -0.8)):              # o beiral baixo e o alto
        s = 10.0 - y if desce else y
        borda = next(p for p in c.panos if abs(p.s - s) < 1.0)
        no_meio = {(round(a, 3), round(b, 3)): d for a, b, d in vcb._acrescimos(c, borda, c.ce(0.0))}                   # noqa: SLF001
        assert no_meio == {(0.0, 1.5): pytest.approx(-2.0 + 0.9), (1.5, 5.0): pytest.approx(h1 + 0.9), (5.0, 10.0): pytest.approx(h1 + 0.5),
                           (10.0, 15.0): pytest.approx(h2 + 0.5), (15.0, 20.0): pytest.approx(h2 + 0.2), (20.0, 28.5): pytest.approx(h1 + 0.2),
                           (28.5, 30.0): pytest.approx(-2.0 + 0.2)}
    texto = vcb.quadro(e)[0][1][-1][1]
    assert "Oitões: -2,00; no beiral alto: -1,80 até 10,0 m do oitão, -0,80 no resto; no beiral baixo: -1,80 até 10,0 m do oitão, -1,40 no resto" in texto


def test_h_ate_a_ponta_do_beiral_baixo(monkeypatch):
    """Beiral de 1 m a 10°: a ponta baixa fica 0,176 m abaixo da terça; h/b com b = 10 m entre paredes."""
    _p, e = uma_agua(monkeypatch, beiral=1.0)
    (c,), _ = vcb.coberturas(e)
    assert c.h == pytest.approx(5.0 - T10) and c.h_b == pytest.approx((5.0 - T10) / 10.0) and c.b == pytest.approx(12.0)


def test_uma_agua_curta_fica_toda_no_primeiro_trecho(monkeypatch):
    """a = 2b: os dois trechos de b se encontram no meio."""
    _p, e = uma_agua(monkeypatch)
    (c,), _ = vcb.coberturas(e)
    borda = next(p for p in c.panos if p.s < 1.0)
    assert {round(d, 6) for *_t, d in vcb._acrescimos(c, borda, c.ce(math.pi / 2))} == {-1.0}      # −2,0 sobre −1,0        # noqa: SLF001
    assert "nos beirais: -2,00" in vcb.quadro(e)[0][1][-1][1]


# --- paredes --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("a, b, h, ao_longo, perpendicular", [
    (30, 10, 4, 7.5, 5.0),          # max(3,3; 7,5) e b/2, abaixo de 2h = 8
    (60, 24, 5, 10.0, 10.0),        # max(8; 15) e 12, limitados a 2h = 10
    (40, 20, 3, 6.0, 6.0)])
def test_faixa_das_paredes_ate_2h(a, b, h, ao_longo, perpendicular):
    assert vp.laterais(True, a, b, h)[0][0] == pytest.approx(ao_longo) and vp.laterais(True, a, b, h)[1][0] == pytest.approx(a / 2)
    assert vp.laterais(False, a, b, h)[0][0] == pytest.approx(perpendicular)


def test_ce_medio_da_parede_lateral_com_2h():
    """60 × 24 m, h = 5 m (a/b = 2,5; h/b = 0,21), vento perpendicular: −0,9 em 10 m e −0,5 nos outros 14 m."""
    from estructo.analitico import vento_paredes as vpa
    f = vpa.Faixa(0, (1.0, 0.0), (0.0, 0.0), (60.0, 24.0), 5.0, 0.0, 5.0)
    assert f.ce(math.pi / 2, 0, 1, 0.0, 24.0) == pytest.approx((-0.9 * 10 - 0.5 * 14) / 24)
    assert f.trechos_ce(-math.pi / 2, 0, 1) == [pytest.approx((14.0, 24.0, -0.9)), pytest.approx((0.0, 14.0, -0.5))]


@pytest.mark.parametrize("lido", [True, False])
def test_h_da_parede_ate_o_beiral_acima_do_ultimo_piso(monkeypatch, lido):
    """Último piso a 5 m e o telhado 1 m acima (treliça alta no apoio): h = 6 m, e não 5 (nota 1 da Tabela 6). Telhado que não se lê: a peça mais alta."""
    from estructo.analitico import vento_paredes as vpa
    p, e = base.galpao()
    e.vento.paredes = True
    assert {f.h for f in vpa.paredes(e)[0]} == {5.0}
    for b in list(e.barras_metalicas):
        if not lido and b.funcao == "Terça":
            e.barras_metalicas.remove(b)
        b.inicio, b.fim = ((x, y, z + 1.0) for x, y, z in (b.inicio, b.fim))
    assert [f.h for f in vpa.paredes(e)[0]] == pytest.approx([6.0 if lido else 6.875])
