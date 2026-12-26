"""AS.4p (D-3980 e D-3981): vento na cobertura em arco.

Oráculos: as Tabelas 15 a 17 da NBR 6123:2023 e as resultantes calculadas à mão sobre o arco de círculo de cada caso."""
import math
from dataclasses import replace

import pytest

from estructo.analitico import cargas, portico
from estructo.analitico import vento_cobertura as vcb
from estructo.cargas import vento_cobertura as vc
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import barras_metalicas as bm
from tests.test_macros_metalicas_met20d import H as H_TESOURA, PASSO, VAO, _galpao, _por, _superiores, _tesoura
from tests.test_vento_cobertura_met21c2 import B, H, L, carregado, galpao, resultante

F = 2.0                                                     # f/ℓ2 = 1/5; H/B = 1/2
R = (B * B / 4 + F * F) / (2 * F)                           # 7,25 m
PHI = math.asin(B / 2 / R)
PARTES = [B / 2 + R * math.sin(-PHI + k * PHI / 3) for k in range(7)]                    # onde o arco se divide em seis partes iguais
TERCAS = tuple(round(B / 2 + R * math.sin(-PHI + k * PHI / 6), 9) for k in range(13))   # uma terça em cada divisão e no meio de cada parte


def no_arco(f=F, vao=B, h=H):
    r = (vao * vao / 4 + f * f) / (2 * f)
    return lambda y: h + math.sqrt(r * r - (y - vao / 2) ** 2) - r + f


def abobada(ys=TERCAS, f=F):
    """O galpão de 10 × 20 m com uma viga curva numa peça só a cada 5 m."""
    z = no_arco(f)
    p, e = galpao(cotas_z=z, ys=ys)
    e.barras_metalicas = [b for b in e.barras_metalicas if b.funcao == "Terça"]
    for x in (0.0, 5.0, 10.0, 15.0, 20.0):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(x, 0.0, z(0.0)), fim=(x, B, z(B)), perfil="W 200 × 26,6",
                                                   funcao="Viga de cobertura", flecha=f, curva_para=bm.ACIMA))
    return p, e


# --- tabelas --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("f_l2, h_l2, esperado", [
    (1 / 5, 0.0, (0.3, -0.3, -0.6, -0.7, -0.6, -0.2)), (1 / 5, 1 / 4, (-0.9, -0.6, -0.8, -0.8, -0.4, -0.2)),
    (1 / 5, 5.0, (-1.8, -1.0, -1.1, -1.2, -0.8, -0.7)), (1 / 10, 1 / 8, (-1.0, -0.4, -0.4, -0.4, -0.4, -0.3)),
    (1 / 10, 1.0, (-1.6, -1.0, -0.8, -0.6, -0.4, -0.3)),
    # no meio das duas flechas e das alturas 1/4 e 1/2: a média das quatro linhas
    (0.15, 0.375, (-1.2, -0.7, -0.7, -0.625, -0.375, -0.25)),
    # parede mais baixa que 1/8 no arco de 1/10: a linha de 1/8
    (1 / 10, 0.05, (-1.0, -0.4, -0.4, -0.4, -0.4, -0.3))])
def test_tabela_15(f_l2, h_l2, esperado):
    assert vc.arco_transversal(f_l2, h_l2) == pytest.approx(esperado)


def test_arco_mais_abatido_que_a_tabela_leva_a_maior_succao():
    """h/ℓ2 = 1/4: a linha de 1/10 contra −0,8 e −0,4 do telhado plano (Tabela 7, θ = 0)."""
    assert vc.arco_transversal(0.05, 0.25) == pytest.approx((-1.2, -0.8, -0.8, -0.4, -0.4, -0.4))


@pytest.mark.parametrize("f_l2, h_l2", [(0.25, 0.5), (0.2, 5.5), (0.15, 1.2)])
def test_fora_da_tabela_15(f_l2, h_l2):
    with pytest.raises(vc.ForaDaTabela):
        vc.arco_transversal(f_l2, h_l2)


# --- o telhado e as resultantes -------------------------------------------------------------------------------------
def test_le_o_arco_das_tercas():
    _p, e = abobada()
    (c,), avisos = vcb.coberturas(e)
    assert avisos == [] and c.forma == vc.EM_ARCO
    assert (c.raio, c.flecha, c.vao, c.h, c.z, c.s_meio) == pytest.approx((R, F, B, H, H + F, B / 2))
    assert c.coberto == pytest.approx(1.0)


@pytest.mark.parametrize("angulo, sentido", [("90", 1), ("270", -1)])
def test_resultante_com_o_vento_perpendicular_a_geratriz(angulo, sentido):
    """Cada parte empurra q·(cpi − Ce) para fora: na vertical pela projeção dela em planta, na horizontal pelo desnível."""
    p, e = abobada()
    s, _av = carregado(p, e)
    q = vcb.pressao_dinamica(e, vcb.coberturas(e)[0][0])
    ce = (-1.2, -0.7, -0.9, -0.8, -0.3, -0.2)[::sentido]
    z = [no_arco()(y) for y in PARTES]
    for cpi, nome in ((0.2, "+0,20"), (-0.3, "-0,30")):
        fz = q * L * sum((cpi - c) * (b - a) for c, a, b in zip(ce, PARTES, PARTES[1:]))
        fy = -q * L * sum((cpi - c) * (b - a) for c, a, b in zip(ce, z, z[1:]))
        assert resultante(s, f"Vento {angulo}° cpi {nome}") == pytest.approx([0.0, fy, fz], rel=1e-5, abs=1e-5)


@pytest.mark.parametrize("ys", [tuple(B * k / 5 for k in range(6)), tuple(B * k / 9 for k in range(10))])
def test_a_resultante_quase_nao_depende_de_onde_ficam_as_tercas(ys):
    fino, largo = (resultante(carregado(*abobada(y))[0], "Vento 90° cpi +0,20") for y in (TERCAS, ys))
    assert largo[2] == pytest.approx(fino[2], rel=0.02)


def test_resultante_com_o_vento_ao_longo_da_geratriz():
    """Quatro quartos de 5 m: −0,8, −0,6, −0,3 e −0,2 em toda a largura."""
    p, e = abobada()
    s, _av = carregado(p, e)
    q = vcb.pressao_dinamica(e, vcb.coberturas(e)[0][0])
    esperado = q * B * 5 * sum(0.2 + c for c in (0.8, 0.6, 0.3, 0.2))
    assert resultante(s, "Vento 0° cpi +0,20") == pytest.approx([0.0, 0.0, esperado], rel=1e-5, abs=1e-5)
    ponta = lambda geo, cc: max(x[0] for x in geo.trecho(cc.barra_id)[:2]) < 5.001  # noqa: E731
    assert resultante(s, "Vento 0° cpi +0,20", ponta)[2] == pytest.approx(q * B * 5 * 1.0, rel=1e-5)
    assert resultante(s, "Vento 180° cpi +0,20", ponta)[2] == pytest.approx(q * B * 5 * 0.4, rel=1e-5)


def test_succao_local_das_pontas_so_nas_tercas():
    """Tabela 17 e Figura 7-b: −1,8 em 0,1 do vão de 10 m, ou 1 m, em cada extremidade. Com o vento a 0°, falta −1,0 na primeira e −1,6 na última."""
    p, e = abobada()
    s, _av = carregado(p, e)
    local, de_qual = vcb.com_succao_local(e, s)
    q = vcb.pressao_dinamica(e, vcb.coberturas(e)[0][0])
    assert de_qual["Vento 0° cpi +0,20"] == "Vento 0° sucção local"
    assert resultante(local, "Vento 0° sucção local")[2] == pytest.approx(q * B * 1.0 * (1.0 + 1.6), rel=1e-5)


@pytest.mark.parametrize("telhado", [cj.ARCO, cj.ARCO_CURVO])
def test_a_tesoura_em_arco_da_macro_leva_o_vento(telhado):
    """Tesoura de 12 m com 1,5 m de flecha (f/ℓ2 = 1/8) a cada 5 m, em 15 m, com a parede na metade do vão."""
    p, e = _galpao()
    t = _tesoura(e, contorno=telhado)
    _por(e, cj.TERCAS, base=_superiores(t))
    e.vento.v0, e.vento.paredes, e.vento.excentricidade = 40.0, False, 0.0
    (c,), avisos = vcb.coberturas(e)
    assert avisos == [] and c.forma == vc.EM_ARCO
    assert c.flecha == pytest.approx(1.5, rel=0.03) and c.vao == pytest.approx(VAO, rel=0.01) and c.coberto == pytest.approx(1.0, abs=0.01)
    r = (6.0 ** 2 + 1.5 ** 2) / 3.0
    phi = math.asin(6.0 / r)
    ys = [r * math.sin(-phi + k * phi / 3) for k in range(7)]
    menor, maior = (-1.5, -1.0, -0.7, -0.5, -0.4, -0.3), (-1.2, -0.7, -0.9, -0.8, -0.3, -0.2)
    ce = [a + 0.25 * (b - a) for a, b in zip(menor, maior)]
    esperado = vcb.pressao_dinamica(e, c) * 3 * PASSO * sum((0.2 - x) * (b - a) for x, a, b in zip(ce, ys, ys[1:]))
    s, _av = carregado(p, e)
    assert resultante(s, "Vento 0° cpi +0,20")[2] == pytest.approx(esperado, rel=0.02)
    assert c.h == pytest.approx(H_TESOURA, abs=0.6)


def test_beiral_do_banzo_curvo_soma_a_terca_da_borda():
    """Com a peça curva passando da última terça, o pano vai até a ponta dela."""
    _p, e = abobada(TERCAS[1:-1])
    (c,), avisos = vcb.coberturas(e)
    assert avisos == [] and c.forma == vc.EM_ARCO
    assert (c.s0, c.s1, c.coberto) == pytest.approx((0.0, B, 1.0), abs=1e-6)


def test_arco_abatido_nunca_leva_menos_que_o_telhado_plano():
    """Flecha de 0,12 m em 10 m, h/b = 1/2. Vento ao longo: até 5 m −0,8 nas duas; de 5 a 10 m −0,6 do arco; de 10 a 15 m −0,3 e no fim −0,2 (a/b = 2).
    Na terça do beiral, com 0,625 m de telha, a sucção das bordas do telhado plano é −2,0 (Tabela 7), mais que os −1,8 da ponta do arco."""
    ys = tuple(B * k / 8 for k in range(9))
    p, e = abobada(ys, f=0.12)
    (c,), _av = vcb.coberturas(e)
    assert c.abatido and [ce for *_t, ce in c.ce(0.0).faixas(5.0)] == pytest.approx([-0.8, -0.6, -0.3, -0.2])
    alto = replace(c, h=5.5)                                                                     # h/b > 1/2: −1,0 no primeiro trecho do plano
    assert alto.ce(0.0).faixas(5.0)[0] == pytest.approx((0.0, 5.0, -1.0)) and alto.ce(math.pi).faixas(5.0)[0] == pytest.approx((15.0, 20.0, -1.0))
    curto = replace(c, a=10.0, b=6.0, h=4.0, paredes=None)       # comprimento menor que o vão: h/b = 0,667 na Tabela 7, −0,6 a sotavento
    assert {round(curto.ce(g).faixas(9.7, 0.1)[0][2], 3) for g in (math.pi / 2, 3 * math.pi / 2)} >= {-0.6}
    # beirais: 12 m de telhado sobre paredes a 10 m, h = 5,5 m: h/b = 0,55 e não 0,46; −1,0 no primeiro trecho do plano ao longo da geratriz
    largo = replace(c, b=12.0, h=5.5, paredes=(0.0, 20.0, 0.0, 10.0))
    assert largo.h_b == pytest.approx(0.55) and largo.ce(0.0).faixas(5.0)[0][2] == pytest.approx(-1.0)
    beiral = next(x for x in c.panos if x.s < 0.625)
    for angulo in (0.0, math.pi / 2, math.pi, 3 * math.pi / 2):
        coef = c.ce(angulo)
        for a, b, mais in vcb._acrescimos(c, beiral, coef):                                      # noqa: SLF001
            ce = next(x for t0, t1, x in coef.faixas(beiral.s, 0.3125) if t0 <= (a + b) / 2 <= t1)
            assert ce + mais == pytest.approx(-2.0)
        assert sum(b - a for a, b, _m in vcb._acrescimos(c, beiral, coef)) == pytest.approx(L)     # noqa: SLF001


# --- o que não é arco, avisos e tela ----------------------------------------------------------------------------------
@pytest.mark.parametrize("ys", [TERCAS, (0.0, 2.3, 4.0, 6.0, 7.7, 10.0), (0.0, 0.5, 4.9, 5.1, 9.5, 10.0)])
def test_duas_aguas_nao_viram_arco(ys):
    assert vcb.coberturas(galpao(ys=ys)[1])[0][0].forma == vc.DUAS_AGUAS


@pytest.mark.parametrize("z, texto", [
    (lambda y: H + 2.0 * no_arco(3.0, 14.0, 0.0)(y) / 3.0, "lado mais alto"),
    (no_arco(2.5), "acima de 1/5"),
    (lambda y: 3 * H - no_arco()(y), "sem formar um arco")])
def test_arco_fora_da_tabela_sai_com_motivo(z, texto):
    cs, avisos = vcb.coberturas(galpao(cotas_z=z, ys=TERCAS)[1])
    assert cs == [] and any(texto in a for a in avisos)


@pytest.mark.parametrize("outra", [lambda y: H + 0.4 * min(y, B - y), no_arco(1.0), lambda y: H + 0.1 * abs(y - 5) - 0.5])
@pytest.mark.parametrize("arco_antes", [True, False])
def test_telhado_que_muda_de_forma_no_comprimento_nao_e_um_arco_so(outra, arco_antes):
    _p, e = galpao(ys=TERCAS)
    e.barras_metalicas = []
    for k, z in enumerate((no_arco(), outra) if arco_antes else (outra, no_arco())):
        for y in TERCAS:
            e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(10.0 * k, y, z(y)), fim=(10.0 * k + 10.0, y, z(y)),
                                                       perfil="Ue 150 × 60 × 20 × 2,00", funcao="Terça"))
    cs, avisos = vcb.coberturas(e)
    assert not any(c.t1 - c.t0 > 10.1 for c in cs) and avisos


@pytest.mark.parametrize("ys", [(0.0, 1.665, 3.33, 5.0, 6.67, 8.335, 10.0), (0.0, 3.33, 5.0, 6.67, 10.0),
                                (0.0, 1.665, 3.13, 3.53, 5.0, 6.47, 6.87, 8.335, 10.0)])
def test_topo_plano_nao_vira_arco(ys):
    assert not vcb.coberturas(galpao(cotas_z=lambda y: H + 0.15 * min(y, B - y, 3.33), ys=ys)[1])[0]


@pytest.mark.parametrize("ys", [(0.0, 2.5, 5.0, 7.5, 10.0), tuple(1.25 * k for k in range(9)),
                                *((0.0, 1.25, 2.5, 3.75, 5.0 - d, 5.0 + d, 6.25, 7.5, 8.75, 10.0) for d in (0.1, 0.2, 0.3))])
def test_quatro_panos_retos_saem_com_aviso(ys):
    """Quatro panos iguais aos de um arco: não há como distinguir da mansarda pelas terças."""
    z = lambda y: H + (0.48 * min(y, B - y) if min(y, B - y) <= 2.5 else 1.2 + 0.2 * (min(y, B - y) - 2.5))  # noqa: E731
    _p, e = galpao(cotas_z=z, ys=ys)
    assert vcb.coberturas(e)[0][0].forma == vc.EM_ARCO and any("mansarda" in a for a in vcb.avisos_do_edificio(e))
    assert not any("mansarda" in a for a in vcb.avisos_do_edificio(abobada()[1]))


def test_poucas_linhas_de_terca():
    cs, avisos = vcb.coberturas(abobada((1.0, 3.5, 6.5, 9.0))[1])
    assert cs == [] and any("5 linhas de terça" in a for a in avisos)


def test_avisos_do_arco():
    _p, e = abobada(f=0.8)
    avisos = " ".join(vcb.avisos_do_edificio(e))
    assert "mais abatido que 1/10" in avisos and "-1,80" in avisos and "estudo especial" in avisos and "faixa ensaiada" not in avisos
    (c,), _ = vcb.coberturas(e)
    assert "junto às bordas, cpe -2,00" in avisos and "-2,00 na faixa de 1,5 m" in vcb.quadro(e)[0][1][-1][1]
    assert "faixa ensaiada" in " ".join(vcb._ressalvas(replace(c, t1=c.t0 + 40.0)))                  # noqa: SLF001


def test_quadro_da_tela_e_do_relatorio():
    _p, e = abobada()
    (titulo, linhas), = vcb.quadro(e)
    assert titulo.startswith("Cobertura em arco, flecha de 2,00 m no vão de 10,0 m (f/ℓ2 = 0,200), comprimento de 20,0 m")
    textos = dict(linhas)
    assert textos["90° e 270°"].endswith("-1,20; -0,70; -0,90; -0,80; -0,30; -0,20")
    assert textos["0° e 180°"] == "ao longo da geratriz: -0,80 de 0,0 a 5,0 m; -0,60 de 5,0 a 10,0 m; -0,30 de 10,0 a 15,0 m; -0,20 de 15,0 a 20,0 m"
    assert "-1,80 em 1,0 m de cada extremidade" in textos["Só as terças"]
