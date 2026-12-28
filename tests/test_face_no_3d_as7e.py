"""AS.7e: a face de aço sob o cursor do 3D e o ponto marcado nela. Medidas à mão, com a câmera de cima e de frente."""
from __future__ import annotations

import math

import pytest
from test_ajuste_de_pecas_met34 import chapa
from test_macros_de_ligacao_met28 import g  # noqa: F401
from test_recorte_no_encontro_met34 import W310, barra

from estructo.aplicacoes import estrutura_3d as e3
from estructo.aplicacoes import face_no_3d as fc
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.perfis_metalicos import catalogo

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
DE_CIMA, DE_FRENTE, DE_BAIXO, ISO = (90.0, 90.0), (90.0, 0.0), (90.0, -60.0), (60.0, 30.0)
RET = [(0.0, 0.0), (0.6, 0.0), (0.6, 0.4), (0.0, 0.4)]


@pytest.fixture
def m(g):  # noqa: F811
    """Uma chapa deitada de 600 × 400 × 10 e uma viga W310 em x, longe do galpão."""
    g.c = chapa(g, "C1", (30.0, 5.0, 10.0), X, Y, RET, 10.0, ps.CENTRADA)
    g.b = barra(g, "L1", (30.0, 0.0, 10.0), (36.0, 0.0, 10.0), W310)
    return g


def camera(olhar, alvo, escala=1000.0):
    return e3.Camera(math.radians(olhar[0]), math.radians(olhar[1]), escala, alvo, 800.0, 600.0)


def apontar(m, olhar, ponto, escala=1000.0, desvio=(0.0, 0.0), anterior=None, face=None, **k):
    """(a face, o ponto) com o cursor em cima deste ponto do edifício, mais o desvio em pixels."""
    cam = camera(olhar, ponto, escala)
    q = (400.0 + desvio[0], 300.0 + desvio[1])
    face = face or fc.Faces(m.e).sob(cam, q)
    return face, fc.apontar(face, cam, q, anterior, **k) if face is not None else None


def test_a_chapa_vista_de_cima_e_de_baixo(m):
    face, a = apontar(m, DE_CIMA, (30.2, 5.13, 10.0))
    assert face.id == m.c.id and face.nome == "C1"
    assert face.vista.normal == pytest.approx(Z) and face.vista.u == pytest.approx(X) and face.vista.origem == pytest.approx((30.0, 5.0, 10.005))
    assert a.ponto == pytest.approx((30.2, 5.13, 10.005)) and a.tipo == ""
    face, a = apontar(m, DE_BAIXO, (30.2, 5.13, 9.995))
    # por baixo, a face é a outra e a horizontal continua para a direita da tela
    assert face.vista.normal == pytest.approx((0.0, 0.0, -1.0)) and face.vista.u == pytest.approx(X) and a.ponto[2] == pytest.approx(9.995)


def test_o_ponto_livre_se_arredonda_a_partir_do_canto(m):
    _face, a = apontar(m, DE_CIMA, (30.2, 5.13, 10.0), desvio=(2.0, 1.0))                 # 2 mm e 1 mm fora
    assert a.ponto == pytest.approx((30.2, 5.13, 10.005))


def test_capturas_na_face(m):
    for onde, tipo, certo in (((30.0, 5.0), "Canto", (0.0, 0.0)), ((30.3, 5.4), "Meio", (0.3, 0.4)), ((30.3, 5.2), "Centro", (0.3, 0.2))):
        face, a = apontar(m, DE_CIMA, (*onde, 10.0), desvio=(3.0 if onde[0] < 30.3 else -3.0, -3.0 if onde[1] < 5.4 else 3.0))
        assert a.tipo == tipo and face.vista.no_plano(a.ponto) == pytest.approx((*certo, 0.0), abs=1e-6)
    # no eixo do meio, a outra medida segue o cursor
    face, a = apontar(m, DE_CIMA, (30.1, 5.2, 10.0), desvio=(0.0, 4.0))
    assert a.tipo == "Eixo" and face.vista.no_plano(a.ponto) == pytest.approx((0.1, 0.2, 0.0), abs=1e-6)
    # e o centro de um furo que já existe
    m.e.parafusos_metalicos.append(ps.ParafusosMetalicos("FU1", lugares=[(30.123, 5.077, 10.0)], direcao=(0.0, 0.0, -1.0), tipo=ps.FURO, furo=18.0))
    face, a = apontar(m, DE_CIMA, (30.123, 5.077, 10.0), desvio=(3.0, 3.0))
    assert a.tipo == "Furo" and face.vista.no_plano(a.ponto) == pytest.approx((0.123, 0.077, 0.0), abs=1e-6)


def test_depois_do_primeiro_ponto_o_plano_nao_muda(m):
    face, a = apontar(m, DE_CIMA, (30.2, 5.13, 10.0))
    _f, b = apontar(m, DE_CIMA, (30.7, 5.13, 10.0), anterior=a.ponto, face=face)          # já fora da chapa
    assert b.ponto == pytest.approx((30.7, 5.13, 10.005))
    # no polar, o segundo ponto se alinha com o centro
    _f, b = apontar(m, DE_CIMA, (30.26, 5.13, 10.0), desvio=(0.0, 4.0), anterior=a.ponto, face=face, em_circulo=True)
    assert b.ponto == pytest.approx((30.26, 5.13, 10.005)) and b.tipo == "Eixo"


def test_a_mesa_e_a_alma_do_perfil(m):
    p = catalogo()[W310]
    h, tw, bf = p.h / 1000.0, p.tw / 1000.0, p.b / 1000.0
    face, a = apontar(m, DE_CIMA, (33.0, 0.03, 10.0))
    assert face.id == m.b.id and face.vista.normal == pytest.approx(Z) and face.vista.u == pytest.approx(X)
    assert a.ponto[2] == pytest.approx(10.0 + h / 2) and face.vista.no_plano(a.ponto)[1] == pytest.approx(bf / 2 + 0.03, abs=0.003)
    face, a = apontar(m, DE_FRENTE, (33.02, 0.0, 10.05))
    assert face.vista.normal == pytest.approx((0.0, -1.0, 0.0)) and face.vista.v == pytest.approx(Z) and a.ponto[1] == pytest.approx(-tw / 2, abs=1e-5)
    # a altura se conta da mesa de baixo do perfil, e não do começo da curva
    assert face.vista.origem[2] == pytest.approx(10.0 - h / 2)
    # na espessura da mesa e na curva vale a face plana do lado
    face, _a = apontar(m, ISO, (33.0, bf / 2, 10.0 + h / 2 - 0.002))
    assert face is not None and face.vista.normal == pytest.approx(Z)


def test_o_canto_da_chapa_ganha_do_que_esta_atras_dela(m):
    atras = chapa(m, "C2", (29.0, 4.0, 9.5), X, Y, [(0.0, 0.0), (3.0, 0.0), (3.0, 3.0), (0.0, 3.0)], 10.0, ps.CENTRADA)
    cam = camera(DE_CIMA, (30.0, 5.0, 10.0))
    faces = fc.Faces(m.e)
    q = (396.0, 304.0)                                                                    # 4 mm para fora do canto: a visada só fura a de trás
    assert faces.sob(cam, q).id == atras.id and faces.com_os_cantos(cam, q).id == m.c.id
    assert fc.apontar(faces.com_os_cantos(cam, q), cam, q).tipo == "Canto"
    assert faces.com_os_cantos(cam, (380.0, 304.0)).id == atras.id                        # longe do canto, não
    # vista de baixo, a grande está na frente e o canto da outra não aparece
    cam = camera((90.0, -60.0), (30.0, 5.0, 9.995))
    assert faces.com_os_cantos(cam, q).id == atras.id


def test_a_da_frente_e_nada_no_vazio(m):
    atras = chapa(m, "C2", (30.0, 5.0, 9.5), X, Y, RET, 10.0, ps.CENTRADA)
    face, _a = apontar(m, DE_CIMA, (30.2, 5.13, 10.0))
    assert face.id == m.c.id and atras.id != m.c.id
    assert fc.Faces(m.e, {atras.id}).sob(camera(DE_CIMA, (30.2, 5.13, 10.0)), (400.0, 300.0)).id == atras.id          # a outra está oculta
    assert apontar(m, DE_CIMA, (32.0, 3.0, 10.0))[0] is None
    assert fc.Faces(m.e, {m.c.id}).sob(camera(DE_FRENTE, (30.2, 5.0, 10.0)), (400.0, 300.0)) is None                  # de topo, a chapa não mostra a face


def test_chapa_inclinada_e_de_pe(m):
    s = math.sqrt(0.5)
    c = chapa(m, "C3", (40.0, 5.0, 10.0), Y, (0.0, 0.0, 1.0), RET, 10.0, ps.CENTRADA)     # de pé, em YZ
    face, a = apontar(m, ISO, c.ponto(0.2, 0.25))
    assert face.id == c.id and abs(face.vista.normal[0]) == pytest.approx(1.0) and face.vista.v == pytest.approx(Z)
    assert a.ponto[2] == pytest.approx(10.25, abs=0.0051)
    c = chapa(m, "C4", (50.0, 5.0, 10.0), X, (0.0, s, s), RET, 10.0, ps.CENTRADA)
    face, _a = apontar(m, (90.0, 40.0), c.ponto(0.2, 0.25))
    assert face.vista.u == pytest.approx(X) and face.vista.v == pytest.approx((0.0, s, s))


def test_a_aba_da_chapa_dobrada(m):
    from estructo.modelo import trabalho_em_chapas as tc
    m.h.executar(tc.criar_aba(m.e, m.c.id, 1, 0.100, 90.0, 12.0))
    face, a = apontar(m, (180.0, 0.0), (30.6, 5.2, 10.06))                                # de frente para a aba, que sobe no lado de x = 600
    assert face.id == m.c.id and abs(face.vista.normal[0]) == pytest.approx(1.0) and face.vista.v == pytest.approx(Z)
    assert a.ponto[1] == pytest.approx(5.2) and a.ponto[2] == pytest.approx(10.06, abs=0.0051)
    # a parte que ficou deitada continua a ser outra face, e a curva não é nenhuma
    assert apontar(m, DE_CIMA, (30.2, 5.13, 10.0))[0].vista.normal == pytest.approx(Z)
    s = 0.022 * math.sqrt(0.5)                                                            # o meio do arco de fora: raio 12 + 10, centro em (600; 17)
    assert apontar(m, (180.0, 45.0), (30.6 + s, 5.2, 10.017 - s))[0] is None
