"""SE.9b: a estaca como fonte de recalque, com várias sondagens. Oráculos: o Mindlin do FundaCalc e contas à mão."""
import math

import numpy as np
import pytest

from estructo.fundacoes.estacas.calculadora import CamadaSolo
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.estacas.fundacalc import recalque as rec
from estructo.fundacoes.interacao import fonte as ft
from estructo.fundacoes.interacao import profundas
from estructo.fundacoes.interacao.perfis import Perfil

D, L, KGF2 = 0.40, 8.0, 98.0665
PERIMETRO = math.pi * D


def furo(nome="A", n=10.0, solo="Areia", fim=20, **k):
    return Perfil(nome, (CamadaSolo(0.0, float(fim), solo),), tuple((float(z), float(n)) for z in range(1, fim + 1)), **k)


def fonte(perfis, topo=0.0, comprimento=L, d=D):
    return ft.Fonte(perfis, pm.PM_CIRCULAR, d, topo, comprimento)


def grupo(perfis, carga=300.0, pos=((0.0, 0.0),), **k):
    return profundas.estacas_do_grupo(perfis, pm.PM_CIRCULAR, D, 0.0, L, list(pos), carga, **k)


def test_mindlin_vetorial_igual_ao_do_fundacalc():
    for c, r, z, nu in ((3.0, 0.2, 8.0, 0.35), (8.0, 1.5, 9.0, 0.30), (0.5, 4.0, 20.0, 0.2)):
        assert ft.mindlin(c, r, z, nu) / 5000.0 == pytest.approx(rec.mindlin(1.0, c, r, z, 5000.0, nu), rel=1e-12)


def test_perfil_medio_a_mao():
    """Furos de areia N = 10 e N = 20, pesos 0,75 e 0,25. Atrito 0,014·1000·N/3,5 = 40 e 80 kPa: média 50; ponta 4000 e 8000: 5000 kPa.
    E = 500 e 700: 550 kgf/cm². n_h pelo gráfico da areia: 300 + 200·3/13 e 500: 384,6 tf/m⁴."""
    f = fonte([(furo("A"), 0.75), (furo("B", 20.0), 0.25)])
    assert f.lateral == pytest.approx(50.0 * PERIMETRO * L)
    assert f.resistencia - f.lateral == pytest.approx(5000.0 * math.pi * D ** 2 / 4.0)
    assert f.subcamadas(8.0, 12.5)[:, 2] == pytest.approx([550.0 * KGF2] * 5)
    assert f.coeficiente_horizontal(1.0, 2.0) == pytest.approx(2.0 * (0.75 * (300.0 + 600.0 / 13.0) + 125.0) * 9.80665)
    assert fonte([(furo("A"), 0.5), (furo("B"), 0.5)]).recalques([0.0, 1.5])[0] == pytest.approx(fonte(furo()).recalques([0.0, 1.5])[0])
    with pytest.raises(ValueError, match="somar 1"):
        fonte([(furo(), 0.5)])


def test_recalque_no_perfil_medio_nao_e_a_media_dos_recalques():
    """E médio 600 entre 500 e 700: o recalque do solo é o do E = 500 × 500/600."""
    a, b = furo("A"), furo("B", 20.0)
    medio, so_a = fonte([(a, 0.5), (b, 0.5)]).recalques([0.0])[0], fonte(a).recalques([0.0])[0]
    assert medio == pytest.approx(so_a * 500.0 / 600.0, rel=1e-9)


def test_furos_com_bocas_diferentes():
    """O mesmo terreno furado de 2 m mais alto: na boca do primeiro, as camadas e as leituras coincidem."""
    solo = Perfil("A", (CamadaSolo(0.0, 5.0, "Argila"), CamadaSolo(5.0, 20.0, "Areia")), tuple((float(z), 5.0 + z) for z in range(1, 21)),
                  cota_boca=100.0)
    alto = Perfil("B", (CamadaSolo(0.0, 7.0, "Argila"), CamadaSolo(7.0, 22.0, "Areia")), tuple((float(z), 3.0 + z) for z in range(1, 23)),
                  cota_boca=102.0)
    igual = ft.na_mesma_boca(alto, 100.0)
    assert igual.camadas == solo.camadas and igual.spt == solo.spt
    a, m = fonte(solo), fonte([(solo, 0.5), (alto, 0.5)])
    assert (m.lateral, m.resistencia) == pytest.approx((a.lateral, a.resistencia))


def test_rocha_de_um_furo_encurta_a_estaca():
    rocha = Perfil("R", (CamadaSolo(0.0, 6.0, "Areia"), CamadaSolo(6.0, 20.0, pm.ROCHA_SA)), furo().spt)
    f = fonte([(furo(), 0.5), (rocha, 0.5)])
    assert f.comprimento == pytest.approx(6.0)
    assert "rocha" in grupo([(furo(), 0.5), (rocha, 0.5)])[0].avisos[0]


def test_vizinha_com_o_proprio_solo():
    """A vizinha igual, dada como `Fonte`, causa o mesmo recalque; na areia com N = 6 (E = 200 no lugar de 500 kgf/cm²), 2,5 vezes. Com 200 kN,
    abaixo da resistência lateral das duas."""
    so = grupo(furo())[0].recalque

    def causa(*outra):
        return grupo(furo(), vizinhas=[(1.5, 0.0, 200.0, *outra)])[0].recalque - so
    assert causa(fonte(furo())) == pytest.approx(causa())
    assert causa(fonte(furo("C", n=6.0))) == pytest.approx(causa() * 500.0 / 200.0)


def test_vizinha_mais_curta_no_nivel_da_minha_ponta():
    """O ponto fica na minha ponta, a 8 m, com a vizinha de 5 m: Mindlin do FundaCalc somado aqui entre 8 e 20 m."""
    curta = fonte(furo(), comprimento=5.0)
    cs = (np.arange(500) + 0.5) * 5.0 / 500
    esperado = np.mean([rec.mindlin(1.0, c, 2.0, 8.0, 500.0 * KGF2, 0.35) - rec.mindlin(1.0, c, 2.0, 20.0, 500.0 * KGF2, 0.35) for c in cs])
    assert curta.recalques([2.0], cota=-8.0)[0][0] == pytest.approx(esperado, rel=1e-4)


def test_criterios_do_fundacalc_recusam_a_media():
    with pytest.raises(ValueError, match="critérios da interação"):
        grupo([(furo(), 1.0)], par=pm.Parametros())


def test_bloco_largo_com_vizinha_igual_dada_como_fonte():
    """3 × 3 estacas a cada 6 m: o indeslocável do bloco desce a 2·B = 24,8 m da ponta, abaixo da sondagem, e vale para a vizinha dos dois
    modos. Um furo mais curto no mesmo solo uniforme não muda o que a vizinha causa."""
    pos = [(6.0 * i, 6.0 * j) for i in (-1, 0, 1) for j in (-1, 0, 1)]

    def recalques(*outra):
        return [e.recalque for e in grupo(furo(), 1800.0, pos, vizinhas=[(9.0, 0.0, 600.0, *outra)])]
    assert recalques(fonte(furo())) == pytest.approx(recalques(), rel=1e-9)
    assert recalques(fonte(furo(fim=12))) == pytest.approx(recalques(), rel=1e-9)
    assert np.mean(recalques()) > np.mean([e.recalque for e in grupo(furo(), 1800.0, pos)])


@pytest.mark.parametrize("carga", [200.0, 600.0])
def test_vizinha_medida_de_outra_boca(carga):
    """O mesmo terreno: a boca da vizinha está 1 m acima, num aterro sem leitura, e a cabeça dela 1 m mais funda. A profundidade maior
    só mexe pouco no Mindlin; a cota do ponto e o indeslocável têm de acompanhar."""
    alto = Perfil("B", (CamadaSolo(0.0, 21.0, "Areia"),), tuple((z + 1.0, n) for z, n in furo().spt), cota_boca=1.0)
    f = fonte(alto, topo=1.0)
    assert (f.lateral, f.resistencia) == pytest.approx((fonte(furo()).lateral, fonte(furo()).resistencia))
    # referência: Mindlin do FundaCalc nas profundidades da boca alta, entre a ponta (9 m) e o fim da sondagem (21 m)
    e, nu = 500.0 * KGF2, 0.35

    def u(c):
        return rec.mindlin(1.0, c, 1.5, 9.0, e, nu) - rec.mindlin(1.0, c, 1.5, 21.0, e, nu)
    atrito = min(carga, f.lateral)
    esperado = atrito * np.mean([u(1.0 + (i + 0.5) * L / 800) for i in range(800)]) + (carga - atrito) * u(9.0)
    so = grupo(furo())[0].recalque
    assert grupo(furo(), vizinhas=[(1.5, 0.0, carga, f)])[0].recalque - so == pytest.approx(esperado, rel=1e-3)


def test_encurtamento_com_a_cabeca_enterrada():
    """Atrito uniforme: P·L/(2·E·A), também com a cabeça a 3 m da boca; na ponta, P·L/(E·A)."""
    f = fonte(furo(), topo=3.0)
    assert f.encurtamento() == pytest.approx((L / 2.0 / f.ea, L / f.ea))


def test_ponto_acima_do_terreno_da_vizinha():
    f = fonte(furo(cota_boca=-10.0))
    assert f.recalques([1.5], cota=-8.0)[0] == pytest.approx(f.recalques([1.5], cota=-10.0)[0])


def test_curva_ao_longe_igual_a_conta_direta():
    """De 0,4 m a 200 m: nas distâncias sorteadas, a menos de 1e-5 do que a estaca causa a 1 m, no atrito e na ponta."""
    f = fonte(furo())
    d = np.exp(np.random.default_rng(3).uniform(np.log(0.4), np.log(200.0), 200))
    direto, curva, a_1m = (np.array(x) for x in (f.recalques(d, -8.0), f.recalques_ao_longe(d, -8.0), f.recalques([1.0], -8.0)))
    assert np.abs(curva - direto).max(axis=1) == pytest.approx([0.0, 0.0], abs=1e-5 * a_1m.min())
