"""V.13: testes do `detalhamento.py` do VigaCalc (arranjo das barras, 18.3.2.2; pele, 17.3.5.2.3) e da coerência
entre dimensionar e verificar, copiados do app sem mudar oráculo (D-281). Ficam de fora os que passam pelo `viga.py`
do app (porta-estribos e diagrama decalado: V.6) e o da largura colaborante (a função do app não veio; o V.1 tem a sua, com
oráculo próprio)."""

import pytest

from estructo.vigas import detalhamento as dt
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm


def test_espacamentos_minimos_18_3_2_2():
    assert dt.espacamentos(10, 19) == pytest.approx((2.28, 2.0))
    assert dt.espacamentos(25, 19) == pytest.approx((2.5, 2.5))
    assert dt.espacamentos(16, 25) == pytest.approx((3.0, 2.0))


def test_arranjo_sem_camada_de_uma_barra():
    arr = dt.arranjar(5, 16, bw=20, c=2.5, phi_t=5, d_agregado=19)
    assert arr.por_camada == [3, 2]
    assert sum(arr.por_camada) == len(arr.barras) == 5


def test_barras_encostadas_nos_estribos():
    arr = dt.arranjar(3, 20, bw=25, c=3.0, phi_t=6.3, d_agregado=19)
    xs = sorted(b.x for b in arr.barras)
    assert xs[0] == pytest.approx(3.0 + 0.63 + 1.0)
    assert xs[-1] == pytest.approx(25 - 3.0 - 0.63 - 1.0)
    assert arr.ah == pytest.approx((25 - 2 * 3.63 - 3 * 2.0) / 2)


def test_arranjo_impossivel():
    with pytest.raises(dt.ErroDetalhamento, match="Não cabem"):
        dt.arranjar(2, 25, bw=10, c=3.0, phi_t=5, d_agregado=19)
    with pytest.raises(dt.ErroDetalhamento, match="pelo menos 2"):
        dt.arranjar(1, 16, bw=20, c=2.5, phi_t=5, d_agregado=19)


def test_barras_para_area():
    assert dt.barras_para_area(8.23, 16) == 5
    assert dt.barras_para_area(0.3, 10) == 2
    assert dt.barras_para_area(pm.area_barra(12.5) * 3, 12.5) == 3


def test_armadura_de_pele():
    assert dt.armadura_pele(20, 60) is None
    assert dt.armadura_pele(20, 80) == pytest.approx(1.6)
    assert dt.armadura_pele(60, 200) == pytest.approx(10.0)          # limitada a 5 cm²/m


@pytest.mark.parametrize("args", [
    dict(bw=20, h=50, d_linha=5, fck=25, mk=10_000),
    dict(bw=20, h=50, d_linha=5, fck=25, mk=25_000, d_linha_comp=4),        # armadura dupla
    dict(bw=15, h=50, d_linha=5, fck=25, mk=26_000, bf=40, hf=8),          # T com dupla
    dict(bw=20, h=60, d_linha=5, fck=70, mk=30_000),                       # grupo II
])
def test_verificar_a_armadura_calculada_devolve_md(args):
    """Com as áreas exatas do dimensionamento nas posições estimadas, MRd = Md."""
    r = fx.dimensionar(**args)
    if r.as_calc < r.as_min:
        pytest.skip("armadura mínima")
    camadas = [fx.Camada(r.as_calc, r.d)]
    if r.armadura_dupla:
        camadas.append(fx.Camada(r.as_comp, r.d_linha_comp))
    v = fx.verificar(r.sec, camadas, r.conc, r.aco, positivo=r.positivo)
    assert v.mrd == pytest.approx(r.md, rel=1e-6)
    assert v.x == pytest.approx(r.x, rel=1e-6)


def test_verificacao_dominio_4():
    sec, c, a = fx.secao(20, 50), fx.concreto(25), fx.aco(500)
    v = fx.verificar(sec, [fx.Camada(25.0, 45)], c, a)
    assert v.dominio == "4" and not v.ductil and not v.ok
    assert v.eps_s < a.eps_yd
    assert any("Domínio 4" in t for t in v.avisos)


def test_barras_fora_da_secao():
    sec, c, a = fx.secao(20, 50), fx.concreto(25), fx.aco(500)
    with pytest.raises(fx.ErroEntrada, match="dentro da seção"):
        fx.verificar(sec, [fx.Camada(5.0, 52)], c, a)
    with pytest.raises(fx.ErroEntrada, match="metade tracionada"):
        fx.verificar(sec, [fx.Camada(5.0, 20)], c, a)


def test_verificacao_momento_negativo_usa_bw_na_secao_t():
    c, a = fx.concreto(30), fx.aco(500)
    t = fx.verificar(fx.secao(20, 50, 100, 10), [fx.Camada(6.0, 45)], c, a, positivo=False)
    ret = fx.verificar(fx.secao(20, 50), [fx.Camada(6.0, 45)], c, a)
    assert t.mrd == pytest.approx(ret.mrd)


def test_pele_respeita_area_e_espacamento():
    # h = 80: 1,6 cm² por face; entre y = 6 e y = 74 cm (68 cm) cabem 3 barras a 17 cm
    p = dt.armar_pele(1.6, 8, bw=20, c=2.5, phi_t=5, y_sup=6, y_inf=74)
    assert p.n_face == 4                                       # 4 Ø8 = 2,01 ≥ 1,6 cm²
    assert p.area_adotada >= 1.6
    assert p.s == pytest.approx(68 / 5) and p.s <= 20
    assert len(p.barras) == 8
    xs = sorted({round(b.x, 6) for b in p.barras})
    assert xs == pytest.approx([2.5 + 0.5 + 0.4, 20 - 3.4])
    # área pequena: manda o espaçamento máximo
    p = dt.armar_pele(0.3, 10, bw=20, c=2.5, phi_t=5, y_sup=5, y_inf=125)
    assert p.n_face == 5 and p.s == pytest.approx(20)
