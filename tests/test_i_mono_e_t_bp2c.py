"""BP.2c: I de mesas diferentes e T do escritório. Oráculos: a tabela do AISC para o WT7×26.5, o corte ao meio dos W da Gerdau e contas à mão
pela NBR 8800:2024."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import biblioteca as bb
from estructo.aco import secoes as sc
from estructo.aco.materiais import E, aco
from estructo.modelo import barras_de_aco as mba
from estructo.modelo import perfis_metalicos as pf

GR50 = aco("ASTM A572 Gr. 50")
IN = 25.4
MONO, WT, TS = "IM 500 × 250/150 × 76", "T 177 × 39,4", "TS 200 × 150 × 6,3 × 9,5"
DEFINICOES = {
    MONO: bb.PerfilProprio(MONO, bb.I_MESAS, h=500, b=250, tf=16, b_inf=150, tf_inf=12.5, tw=8),
    WT: bb.PerfilProprio(WT, bb.T_LAMINADO, h=6.96 * IN, b=8.06 * IN, tw=0.370 * IN, tf=0.660 * IN, raio=15),
    TS: bb.PerfilProprio(TS, bb.T_SOLDADO, h=200, b=150, tw=6.3, tf=9.5),
}


def _definicao(nome: str, **mudar) -> bb.PerfilProprio:
    return replace(DEFINICOES[nome], **mudar)


@pytest.fixture
def biblioteca():
    b = bb.Biblioteca()
    for d in DEFINICOES.values():
        bb.guardar_perfil(b, d)
    bb.usar(b)
    yield b
    bb.usar(bb.Biblioteca())


# --- seção ---------------------------------------------------------------------------------------------------------------
def test_t_laminado_contra_a_tabela_do_aisc():
    """WT7×26.5: A 7,80 pol², ȳ 1,38 (da face da mesa), Ix 27,6, Iy 28,8, Zx 8,87, J 0,967."""
    s = sc.de_perfil(bb.perfil(_definicao(WT)))
    p = IN / 1000
    assert s.forma == "T" and not s.soldado
    assert (s.area / p ** 2, s.ix / p ** 4, s.iy / p ** 4, s.zx / p ** 3) == pytest.approx((7.80, 27.6, 28.8, 8.87), rel=0.01)
    assert (s.h - s.yg) / p == pytest.approx(1.38, abs=0.01)
    assert s.j / p ** 4 == pytest.approx(0.967, rel=0.05)


@pytest.mark.parametrize("nome", ["W 310 × 38,7", "W 410 × 60,0", "W 200 × 46,1"])
def test_t_cortado_de_um_w(nome):
    """Metade do W: metade da área e de Iy, e o centroide a Zx/A do corte."""
    w, s = pf.perfil(nome), sc.secao(nome)
    t = sc.de_perfil(bb.perfil(bb.PerfilProprio("T", bb.T_LAMINADO, h=w.h / 2, b=w.b, tw=w.tw, tf=w.tf, raio=1000 * pf.raio_de_concordancia(w))))
    assert (t.area, t.iy, t.yg) == pytest.approx((s.area / 2, s.iy / 2, s.zx / s.area), rel=0.004)
    assert t.ix == pytest.approx(s.ix / 2 - s.area / 2 * (s.zx / s.area) ** 2, rel=0.01)


def test_i_de_mesas_diferentes_a_mao():
    """Mesa de cima 250 × 16, de baixo 150 × 12,5 e alma de 471,5 × 8: A = 4000 + 1875 + 3772 mm²."""
    p = bb.perfil(_definicao(MONO))
    s = sc.de_perfil(p)
    assert (p.b, p.tf, p.mesas) == (250, 16, ((250, 16), (150, 12.5)))
    assert s.soldado and s.mesas == ((0.250, 0.016), (0.150, 0.0125))
    assert s.area == pytest.approx(9647e-6)
    assert s.yg * 1000 == pytest.approx((4000 * 492 + 1875 * 6.25 + 3772 * 248.25) / 9647)
    assert s.iy * 1e12 == pytest.approx((16 * 250 ** 3 + 12.5 * 150 ** 3 + 471.5 * 8 ** 3) / 12)
    assert p.massa == pytest.approx(9647e-6 * 7850, abs=0.01)


def test_mesa_maior_embaixo_e_a_mesma_secao_virada():
    a, b = (sc.de_perfil(bb.perfil(d)) for d in (_definicao(MONO), _definicao(MONO, b=150, tf=12.5, b_inf=250, tf_inf=16)))
    assert b.b == 0.250 and (b.area, b.ix, b.iy, b.zx, b.cw) == pytest.approx((a.area, a.ix, a.iy, a.zx, a.cw))
    assert b.yg == pytest.approx(a.h - a.yg) and b.y0 == pytest.approx(-a.y0)


@pytest.mark.parametrize("nome", DEFINICOES)
def test_o_desenho_e_a_secao_do_calculo(nome):
    p = bb.perfil(_definicao(nome))
    s = sc.de_perfil(p)
    a, ix, iy, xg, yg = sc.do_contorno(pf.contorno(p))
    assert (a, ix, iy) == pytest.approx((s.area, s.ix, s.iy), rel=1e-6)
    assert xg == pytest.approx(0.0, abs=1e-9) and yg + s.h / 2 == pytest.approx(s.yg)
    assert max(y for _, y in pf.contorno(p)) == pytest.approx(p.h / 2000)                     # a mesa do T fica em cima


@pytest.mark.parametrize(("nome", "mudar", "motivo"), [
    (MONO, {"b_inf": 250, "tf_inf": 16}, "mesas iguais"), (MONO, {"b_inf": 0}, "mesa de baixo"), (MONO, {"tf_inf": 490}, "não cabem"),
    (TS, {"tf": 200}, "não cabem"), (WT, {"raio": 200}, "raio"), (WT, {"area": 80.0}, "área publicada")])
def test_medida_que_nao_serve(nome, mudar, motivo):
    with pytest.raises(ValueError, match=motivo):
        bb.perfil(_definicao(nome, **mudar))


@pytest.mark.parametrize("nome", DEFINICOES)
def test_grava_copia_e_volta_igual(nome, biblioteca, tmp_path):
    bb.gravar(biblioteca, tmp_path / "b.json")
    lido = next(d for d in bb.abrir(tmp_path / "b.json").perfis if d.nome == nome)
    p, q = bb.perfil(lido), bb.perfil(bb.de_catalogo(pf.perfil(nome), "Cópia"))
    assert p == pf.perfil(nome)
    assert replace(q, nome=nome, categoria=p.categoria) == replace(p, raio=pytest.approx(p.raio, abs=0.01), area=pytest.approx(p.area, rel=1e-3))


# --- listas ----------------------------------------------------------------------------------------------------------------
def test_serie_sem_perfil_nao_aparece_nas_listas():
    bb.usar(bb.Biblioteca())
    novas = {pf.I_MONO, pf.T_LAMINADO, pf.T_SOLDADO}
    assert not novas & {*mba.familias(), *mba.familias(de_barra=True), *bc.familias()}
    b = bb.Biblioteca()
    bb.guardar_perfil(b, _definicao(TS))
    bb.usar(b)
    try:
        assert novas & {*mba.familias()} == novas & {*mba.familias(de_barra=True)} == novas & {*bc.familias()} == {pf.T_SOLDADO}
        assert mba.parecido("", pf.T_SOLDADO) == TS
    finally:
        bb.usar(bb.Biblioteca())
    assert mba.parecido("", pf.T_SOLDADO) == "" and mba.parecido("W 310 × 38,7", pf.T_SOLDADO) == ""


# --- dimensionamento -------------------------------------------------------------------------------------------------------
def test_compressao_do_t_soldado_a_mao():
    """Alma do T: h é a altura toda (5.1.2.2-d), também no kc da mesa soldada: 4/√(200/6,3) = 0,710."""
    s = sc.de_perfil(bb.perfil(_definicao(TS)))
    assert ba.kc(s) == pytest.approx(4 / math.sqrt(200 / 6.3))
    mesa, alma = ba.elementos(s, GR50)
    raiz = math.sqrt(E / GR50.fy)
    assert (mesa.b, mesa.quantos, mesa.limite) == pytest.approx((0.075, 2, 0.64 * raiz * math.sqrt(4 / math.sqrt(200 / 6.3))))
    assert (alma.b, alma.limite) == pytest.approx((0.200, 0.75 * raiz))


def test_t_no_plano_da_mesa_so_conta_com_a_mesa():
    """D-3573. TS 200 × 150: W = 9,5·150²/6 = 35,6 cm³ e λ = 7,89 < 0,38·√(E/fy) = 9,2; no corte, Aw = 150 × 9,5."""
    s = sc.de_perfil(bb.perfil(_definicao(TS)))
    assert ba.flexao_y(s, GR50).rd == pytest.approx(9.5 * 150 ** 2 / 6 * 1e-6 * GR50.fy / 1.10)
    assert ba.cortante_x(s, GR50).rd == pytest.approx(0.6 * 150 * 9.5 * GR50.fy / 1.10 * 1e-3)
    larga = sc.de_perfil(bb.perfil(_definicao(TS, b=240)))                                     # λ = 12,6: a ponta da mesa flamba antes
    assert ba.flexao_y(larga, GR50).rd < 9.5 * 240 ** 2 / 6 * 1e-6 * GR50.fy / 1.10


def test_cb_do_i_de_mesas_diferentes_na_curvatura_reversa():
    """5.4.2.3: Rm = 0,5 + 2·(Iy,m/Iy)², com Iy,m = 12,5·150³/12 e Iy = 24,369e6 mm⁴; na curvatura simples, 1."""
    s = sc.de_perfil(bb.perfil(_definicao(MONO)))
    assert ba.parametro_rm(s, True) == pytest.approx(0.5 + 2 * (3.515625e6 / 24.36906e6) ** 2, rel=1e-5)
    assert ba.parametro_rm(s, False) == 1.0 and ba.parametro_rm(sc.secao("W 310 × 38,7"), True) == 1.0
    assert ba.fator_cb(100, 50, 0, 50, 0.5) == pytest.approx(12.5 * 100 / (250 + 300) * 0.5)


@pytest.mark.parametrize("esquema", [bc.BIAPOIADA, bc.BIENGASTADA])
def test_barra_carregada_escolhe_a_mesa_comprimida(biblioteca, esquema):
    """Sem travamento, a mesma viga virada de cabeça para baixo resiste menos: a mesa comprimida é a estreita. Na biengastada o momento troca de
    lado, e o Cb leva o Rm."""
    d = bc.DadosBarra(perfil=MONO, aco="ASTM A572 Gr. 50", vao=8.0, esquema=esquema, travamentos=0, permanente=bc.Carga(), variavel=bc.Carga(q=20.0), peso_proprio=False)
    r = bc.calcular(d)
    v = next(v for v in r.verificacoes if v.nome == bc.MX)
    e = r.ultimas[0][1]
    s = sc.secao(MONO)
    if esquema == bc.BIAPOIADA:
        rd = ba.flexao_x(s, GR50, 8.0, 1.136, True).rd
        assert rd > ba.flexao_x(s, GR50, 8.0, 1.136, False).rd
        assert v.resistente == pytest.approx(rd, rel=0.01)
        assert next(p.valor for p in v.passos if p.simbolo == "Cb") == pytest.approx(1.136, abs=0.005)
    else:
        # no apoio, q·L²/12; a L/4, q·L²/96; no meio, q·L²/24
        cb = 12.5 / (2.5 + 3 / 8 + 4 / 2 + 3 / 8) * ba.parametro_rm(s, True)
        assert e.mx.min() < 0 < e.mx.max()
        casos = [max(-e.mx.min(), 0) / ba.flexao_x(s, GR50, 8.0, cb, False).rd, max(e.mx.max(), 0) / ba.flexao_x(s, GR50, 8.0, cb, True).rd]
        assert v.aproveitamento == pytest.approx(max(casos), rel=0.01)


@pytest.mark.parametrize("nome", [WT, TS])
def test_viga_t_com_a_alma_embaixo_e_a_mesa_comprimida(biblioteca, nome):
    d = bc.DadosBarra(perfil=nome, aco="ASTM A572 Gr. 50", vao=3.0, travamentos=0, permanente=bc.Carga(), variavel=bc.Carga(q=5.0), peso_proprio=False)
    v = next(v for v in bc.calcular(d).verificacoes if v.nome == bc.MX)
    assert v.resistente == pytest.approx(ba.flexao_x(sc.secao(nome), GR50, 3.0, 1.0, True).rd)
    para_cima = replace(d, variavel=bc.Carga(q=-5.0))
    v = next(v for v in bc.calcular(para_cima).verificacoes if v.nome == bc.MX)
    assert v.resistente == pytest.approx(ba.flexao_x(sc.secao(nome), GR50, 3.0, 1.0, False).rd)


@pytest.mark.parametrize("nome", [MONO, WT, TS])
def test_malha_de_elementos_finitos_tem_a_secao(biblioteca, nome):
    from estructo.aco import perfil_malha as pm
    s = sc.secao(nome)
    m = pm.gerar(pm.contorno(s), 2.0)
    a = m.larguras * m.t
    p, q = m.sec[m.tiras[:, 0]], m.sec[m.tiras[:, 1]]
    iy, ix = (a[:, None] * (((p + q) / 2 - pm.centroide(m)) ** 2 + (q - p) ** 2 / 12)).sum(axis=0)
    assert (a.sum(), ix, iy) == pytest.approx((s.area, s.ix, s.iy), rel=0.05)


@pytest.mark.parametrize("sinal", [1, -1])
def test_momento_critico_do_i_de_mesas_diferentes_por_elementos_finitos(biblioteca, sinal):
    """Carga uniforme no centro de torção, para baixo e para cima (a mesa larga comprimida resiste mais): o Mcr do Anexo D com Cb = 1,136 e a
    flambagem da casca, que não conhece o αy, concordam em 5 %."""
    from estructo.aco import perfil_malha as pm
    from estructo.aco import perfil_mef as mef
    from test_aco_perfil_mef import _analise, _dados
    vao = 10.0
    m, _, _, e = _analise(_dados(perfil=MONO, vao=vao, variavel=bc.Carga(q=sinal * 5.0)), mef.Opcoes(ponto_da_carga=pm.NO_CENTRO, finura=6))
    mcr = next(x.valor for x in ba.flexao_x(sc.secao(MONO), GR50, vao, 1.136, comprime_em_cima=sinal > 0).passos if x.simbolo == "Mcr")
    assert m.flambagem(e)[0].fator * 5 * vao ** 2 / 8 == pytest.approx(mcr, rel=0.05)
