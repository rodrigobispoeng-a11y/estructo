"""MET.5: barra de aço de um vão com cargas. Oráculos: fórmulas fechadas da viga elástica (Timoshenko, «Resistência dos
Materiais»; tabelas usuais de vigas de um vão) e contas à mão escritas em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco.materiais import E, aco
from estructo.aco.secoes import secao

L, Q, P = 6.0, 10.0, 20.0


def _unitario(esquema: str, q: float, p: float, a: float = L / 2, contidos=()) -> bc.Diagrama:
    return bc.resolver(L, esquema, contidos, a, bc._malha(L, (a, *contidos)), q, p)


@pytest.mark.parametrize("esquema, m_apoio, m_vao, v0, w", [
    (bc.BIAPOIADA, 0.0, Q * L ** 2 / 8, Q * L / 2, 5 * Q * L ** 4 / 384),
    (bc.BIENGASTADA, -Q * L ** 2 / 12, Q * L ** 2 / 24, Q * L / 2, Q * L ** 4 / 384),
    (bc.ENGASTE_APOIO, -Q * L ** 2 / 8, 9 * Q * L ** 2 / 128, 5 * Q * L / 8, Q * L ** 4 / 184.6),
    (bc.BALANCO, -Q * L ** 2 / 2, 0.0, Q * L, Q * L ** 4 / 8)])
def test_carga_distribuida_nos_quatro_esquemas(esquema, m_apoio, m_vao, v0, w):
    d = _unitario(esquema, Q, 0.0)
    assert d.m[0] == pytest.approx(m_apoio, abs=1e-6)
    assert d.m.max() == pytest.approx(m_vao, rel=1e-3, abs=1e-6)
    assert d.v[0] == pytest.approx(v0)
    assert d.w.max() == pytest.approx(w, rel=1e-3)


@pytest.mark.parametrize("esquema, m_apoio, m_carga, w", [
    (bc.BIAPOIADA, 0.0, P * L / 4, P * L ** 3 / 48),
    (bc.BIENGASTADA, -P * L / 8, P * L / 8, P * L ** 3 / 192),
    (bc.ENGASTE_APOIO, -3 * P * L / 16, 5 * P * L / 32, P * L ** 3 / (48 * math.sqrt(5)))])
def test_carga_concentrada_no_meio(esquema, m_apoio, m_carga, w):
    d = _unitario(esquema, 0.0, P)
    assert d.m[0] == pytest.approx(m_apoio, abs=1e-6)
    assert np.interp(L / 2, d.x[::2], d.m[::2]) == pytest.approx(m_carga)
    assert d.w.max() == pytest.approx(w, rel=1e-3)


def test_carga_concentrada_fora_do_meio_salta_o_cortante():
    a = 2.0
    d = _unitario(bc.BIAPOIADA, 0.0, P, a)
    assert d.m.max() == pytest.approx(P * a * (L - a) / L)
    assert (d.v[0], d.v[-1]) == pytest.approx((P * (L - a) / L, -P * a / L))


def test_travamento_vira_apoio_no_plano_das_mesas():
    """Dois vãos iguais de 3 m: momento q·l²/8 no apoio do meio, 9·q·l²/128 no vão, reação de ponta 3·q·l/8."""
    d = _unitario(bc.BIAPOIADA, Q, 0.0, contidos=(3.0,))
    assert d.m.min() == pytest.approx(-Q * 3 ** 2 / 8)
    assert d.m.max() == pytest.approx(9 * Q * 3 ** 2 / 128, rel=2e-3)
    assert d.v[0] == pytest.approx(3 * Q * 3 / 8)


BASE = bc.DadosBarra(perfil="W 310 × 38,7", permanente=bc.Carga(q=8.0), variavel=bc.Carga(q=10.0), travamentos=1)


def _v(r: bc.ResultadoBarra, nome: str) -> bc.Verificacao:
    return next(v for v in r.verificacoes if v.nome == nome)


def test_viga_biapoiada_conta_a_mao():
    """W 310 × 38,7, 6 m, travada no meio: qd = 1,25·0,3795 + 1,5·8 + 1,5·10; Cb do meio vão parabólico, com os momentos
    a 1/4, 1/2 e 3/4 do trecho iguais a 7/16, 3/4 e 15/16 do máximo; flecha 5·q·L⁴/(384·E·I) com a combinação rara."""
    r = bc.calcular(BASE)
    pp = 38.7 * 9.80665e-3
    qd = 1.25 * pp + 1.5 * 8 + 1.5 * 10
    m = _v(r, bc.MX)
    assert m.solicitante == pytest.approx(qd * 36 / 8, rel=1e-6)
    cb = 12.5 / (2.5 + 3 * 7 / 16 + 4 * 3 / 4 + 3 * 15 / 16)
    assert m.resistente == pytest.approx(ba.flexao_x(secao("W 310 × 38,7"), aco("ASTM A572 Gr. 50"), 3.0, cb).rd, rel=1e-6)
    assert _v(r, bc.VY).solicitante == pytest.approx(qd * 3, rel=1e-6)
    flecha = 5 * (pp + 18) * 6 ** 4 / (384 * E * 1e3 * r.secao.ix)
    assert _v(r, "Flecha").solicitante == pytest.approx(flecha * 1e3, rel=1e-5)
    assert _v(r, "Flecha").aproveitamento == pytest.approx(flecha / (6 / 350), rel=1e-5)
    assert [n for n, _ in r.reacoes] == ["Peso próprio", "Permanente", "Variável"]
    assert r.reacoes[2][1][:2] == pytest.approx((30.0, 30.0))


def test_contraflecha_so_abate_a_permanente():
    from dataclasses import replace
    sem = _v(bc.calcular(BASE), "Flecha").solicitante
    pp = 38.7 * 9.80665e-3
    permanente = sem * (pp + 8) / (pp + 18)
    assert _v(bc.calcular(replace(BASE, contraflecha=0.003)), "Flecha").solicitante == pytest.approx(sem - 3, rel=1e-4)
    assert _v(bc.calcular(replace(BASE, contraflecha=0.050)), "Flecha").solicitante == pytest.approx(sem - permanente, rel=1e-4)


def test_terca_inclinada_decompoe_a_gravidade_e_nao_o_vento():
    d = bc.DadosBarra(perfil="W 200 × 26,6", inclinacao=30, travamentos=2, permanente=bc.Carga(), variavel=bc.Carga(q=4.0),
                      vento=bc.Carga(q=-3.0), peso_proprio=False, psi_vento=(0.0, 0.0, 0.0), limite_flecha=250)
    r = bc.calcular(d)
    e = dict(r.ultimas)["1,5·Q"]
    assert e.mx.max() == pytest.approx(1.5 * 4 * math.cos(math.radians(30)) * 36 / 8)
    # três vãos iguais de 2 m no plano das mesas: q·l²/10 sobre os apoios
    assert e.my.min() == pytest.approx(-1.5 * 4 * 0.5 * 4 / 10, rel=1e-6)
    v = dict(r.ultimas)["1,4·V"]
    assert v.mx.min() == pytest.approx(-1.4 * 3 * 36 / 8) and np.abs(v.my).max() == 0
    assert _v(r, "Flexão nos dois planos").aproveitamento > _v(r, bc.MX).aproveitamento


def test_mesa_contida_so_segura_o_momento_que_comprime_em_cima():
    """Com telha na mesa de cima e sucção, a mesa de baixo comprimida continua com Lb = vão."""
    d = bc.DadosBarra(travamentos=0, mesa_contida=True, permanente=bc.Carga(q=3.0), variavel=bc.Carga(),
                      vento=bc.Carga(q=-15.0))
    r = bc.calcular(d)
    s, a = secao(d.perfil), aco(d.aco)
    m = _v(r, bc.MX)
    assert m.combinacao == "PP + G + 1,4·V" and m.modo.startswith("Flambagem lateral")
    assert m.resistente < ba.flexao_x(s, a, 0.0).rd
    so_gravidade = bc.calcular(bc.DadosBarra(travamentos=0, mesa_contida=True))
    assert _v(so_gravidade, bc.MX).resistente == pytest.approx(ba.flexao_x(s, a, 0.0).rd)


def test_axial_com_flexao_amplificada_conta_a_mao():
    d = bc.DadosBarra(permanente=bc.Carga(q=5.0, n=200.0), variavel=bc.Carga(), travamentos=1, peso_proprio=False)
    r = bc.calcular(d)
    s, a = r.secao, r.aco
    n, m0 = 300.0, 1.5 * 5 * 36 / 8
    b1 = 1 / (1 - n / (math.pi ** 2 * E * 1e3 * s.ix / 36))
    m_rd = ba.flexao_x(s, a, 3.0, 12.5 / (2.5 + 3 * 7 / 16 + 4 * 3 / 4 + 3 * 15 / 16)).rd
    n_rd = ba.compressao(s, a, 6.0, 3.0).rd
    axial, momento = n / n_rd, b1 * m0 / m_rd
    esperado = axial + 8 / 9 * momento if axial >= 0.2 else axial / 2 + momento
    assert _v(r, "Axial com flexão").aproveitamento == pytest.approx(esperado, rel=1e-6)
    assert _v(r, "Esbeltez").solicitante == pytest.approx(max(6 / s.rx, 3 / s.ry))


def test_axial_acima_da_flambagem_elastica_nao_atende():
    r = bc.calcular(bc.DadosBarra(perfil="W 150 × 13,0", vao=9.0, travamentos=0, permanente=bc.Carga(q=1.0, n=900.0)))
    assert not r.ok and math.isinf(r.critica.aproveitamento)


def test_tracao_usa_a_area_liquida_e_o_limite_300():
    d = bc.DadosBarra(perfil="TC 114,30 × 6,30", aco="ASTM A36", travamentos=0, peso_proprio=False, permanente=bc.Carga(n=-300.0),
                      variavel=bc.Carga(), area_liquida=0.6)
    r = bc.calcular(d)
    v = _v(r, "Tração")
    area = math.pi * (0.1143 ** 2 - (0.1143 - 0.0126) ** 2) / 4
    assert v.resistente == pytest.approx(min(area * 250 / 1.10, 0.6 * area * 400 / 1.35) * 1e3, rel=2e-3)
    assert _v(r, "Esbeltez").resistente == 300 and "Compressão" not in [x.nome for x in r.verificacoes]


def test_balanco_usa_o_dobro_do_comprimento_e_cb_1():
    d = bc.DadosBarra(esquema=bc.BALANCO, vao=2.0, posicao_p=2.0, travamentos=0, permanente=bc.Carga(p=10.0), variavel=bc.Carga(),
                      peso_proprio=False)
    r = bc.calcular(d)
    v = _v(r, "Flecha")
    assert v.solicitante == pytest.approx(10 * 8 / (3 * E * 1e3 * r.secao.ix) * 1e3) and v.resistente == pytest.approx(4000 / 350)
    assert _v(r, bc.MX).resistente == pytest.approx(ba.flexao_x(r.secao, r.aco, 2.0, 1.0).rd)
    assert r.reacoes[0][1] == pytest.approx((10.0, 0.0, -20.0, 0.0), abs=1e-6)


def test_combinacoes_normais_e_de_servico():
    d = bc.DadosBarra(vento=bc.Carga(q=1.0))
    ultimas = [bc.texto_da_combinacao(c) for c in bc.combinacoes_ultimas(d)]
    assert "1,25·PP + 1,5·G + 1,5·Q + 0,84·V" in ultimas and "1,25·PP + 1,5·G + 1,4·V + 1,2·Q" in ultimas
    assert "PP + G + 1,4·V" in ultimas and len(ultimas) == 10
    raras = [bc.texto_da_combinacao(c) for c in bc.combinacoes_de_servico(d)]
    assert raras == ["PP + G", "PP + G + Q", "PP + G + Q + 0,3·V", "PP + G + V", "PP + G + V + 0,7·Q"]


def test_mais_leve_e_o_primeiro_que_atende():
    r = bc.mais_leve(BASE, [bc.FAMILIAS[0]])
    assert r.ok
    for p in bc.perfis_da_familia(bc.FAMILIAS[0]):
        if p.massa < bc.massa(r.secao) - 1e-9:
            from dataclasses import replace
            assert not bc.calcular(replace(BASE, perfil=p.nome)).ok, p.nome
    baixo = bc.mais_leve(BASE, [bc.FAMILIAS[0]], altura_maxima=0.26)
    assert baixo.ok and baixo.secao.h <= 0.26 and bc.massa(baixo.secao) > bc.massa(r.secao)
    assert bc.mais_leve(bc.DadosBarra(vao=30.0, permanente=bc.Carga(q=500.0), posicao_p=3.0), [bc.FAMILIAS[0]]) is None


@pytest.mark.parametrize("troca, texto", [({"vao": 0.0}, "vão"), ({"posicao_p": 9.0, "permanente": bc.Carga(p=1.0)}, "fora do vão"),
                                          ({"area_liquida": 0.0}, "área líquida"),
                                          ({"permanente": bc.Carga(), "variavel": bc.Carga(), "peso_proprio": False}, "carga")])
def test_dado_invalido_diz_o_motivo(troca, texto):
    from dataclasses import replace
    with pytest.raises(ValueError, match=texto):
        bc.calcular(replace(BASE, **troca))
