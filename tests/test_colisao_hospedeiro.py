"""P.4b: hospedeiro de concreto, C5 fora do concreto, C3 cobrimento e C2 espaçamento (PLANEJAMENTO 12.2).

Oráculos à mão. Viga 20 × 50 cm ao longo de x (0 a 4 m), cobrimento 2,5 cm; pilar 40 × 40 cm em x de 4,00 a 4,40 m,
y de −0,10 a 0,30 m, z de −2,50 a 0,50 m (a viga chega à face x = 4 do pilar).
"""
import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc

VIGA = hp.Prisma("V1", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=4.0,
                 eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))                         # w = u × v = +x
PILAR = hp.Prisma("P1", contorno=((4.0, -0.1), (4.4, -0.1), (4.4, 0.3), (4.0, 0.3)), comprimento=3.0,
                  origem=(0, 0, -2.5))


def _reta(id_, a, b, bitola=10.0, papel="longitudinal"):
    return b3.Barra3D(id=id_, pontos=(a, b), bitola=bitola, papel=papel)


def test_prisma_local_e_intervalos():
    assert VIGA.local((1.0, 0.05, 0.1)) == pytest.approx((0.05, 0.1, 1.0))
    assert VIGA.contem((1.0, 0.05, 0.1)) and not VIGA.contem((4.1, 0.05, 0.1))
    # barra de x = −0,5 a 4,5 a meia altura: dentro de 0 a 4 → t de 0,1 a 0,9
    (iv,) = VIGA.intervalos_dentro((-0.5, 0.1, 0.25), (4.5, 0.1, 0.25))
    assert iv == pytest.approx((0.1, 0.9))


def test_prisma_nao_convexo_tem_dois_intervalos():
    # pilar em U (planta): a reta y = 0,05 atravessa as duas abas e o vão do meio
    u = hp.Prisma("PU", contorno=((0, 0), (0.6, 0), (0.6, 0.4), (0.4, 0.4), (0.4, 0.1), (0.2, 0.1), (0.2, 0.4),
                                  (0, 0.4)), comprimento=3.0)
    (iv,) = u.intervalos_dentro((-0.1, 0.05, 1), (0.7, 0.05, 1))
    assert iv == pytest.approx((0.125, 0.875))
    a, b = u.intervalos_dentro((-0.1, 0.2, 1), (0.7, 0.2, 1))
    assert a == pytest.approx((0.125, 0.375)) and b == pytest.approx((0.625, 0.875))   # x 0–0,2 e 0,4–0,6
    assert not u.convexo and VIGA.convexo


def test_barra_bem_posta_nao_avisa():
    # ø10 em y = z = 4 cm, de x = 0,05 a 3,95: cobrimentos 3,5 cm (lados e fundo) e 4,5 cm (pontas) ≥ 2,5 cm
    # com o envolvente (11,5 mm): 4,0 − 0,575 = 3,425 cm, ainda ≥ 2,5
    b = _reta("N1", (0.05, 0.04, 0.04), (3.95, 0.04, 0.04))
    assert oc.verificar([b], [VIGA]) == []


def test_c3_cobrimento_nominal_e_alerta_envolvente():
    # y = 2,5 cm: lateral 2,5 − 0,5 = 2,0 cm < 2,5 → grave, valor 20 mm
    b = _reta("N1", (0.05, 0.025, 0.04), (3.95, 0.025, 0.04))
    (o,) = oc.cobrimentos([b], [VIGA])
    assert (o.classe, o.severidade, o.ids) == ("C3", "grave", ("N1", "V1"))
    assert o.distancia == pytest.approx(0.020) and o.limite == pytest.approx(0.025)
    # y = 3,03 cm: nominal 3,03 − 0,5 = 2,53 cm ok; envolvente 3,03 − 0,575 = 2,455 cm < 2,5 → leve
    b = _reta("N2", (0.05, 0.0303, 0.04), (3.95, 0.0303, 0.04))
    (o,) = oc.cobrimentos([b], [VIGA])
    assert o.severidade == "leve" and o.distancia == pytest.approx(0.02455)


def test_c5_barra_fora_e_entrada_no_pilar():
    # passa 10 cm da ponta x = 0 da viga e não há nada lá: C5 de 10 cm
    b = _reta("N1", (-0.10, 0.04, 0.04), (2.0, 0.04, 0.04))
    (o,) = oc.fora_do_concreto([b], [VIGA, PILAR])
    assert (o.classe, o.ids) == ("C5", ("N1",)) and o.distancia == pytest.approx(0.10)
    assert o.ponto == pytest.approx((-0.05, 0.04, 0.04))
    # entra no pilar até x = 4,35: dentro da união, sem C5; até 4,50 sai 10 cm pela face x = 4,40
    assert oc.fora_do_concreto([_reta("N2", (3.0, 0.04, 0.04), (4.35, 0.04, 0.04))], [VIGA, PILAR]) == []
    (o,) = oc.fora_do_concreto([_reta("N3", (3.0, 0.04, 0.04), (4.50, 0.04, 0.04))], [VIGA, PILAR])
    assert o.distancia == pytest.approx(0.10)


def test_face_interna_entre_viga_e_pilar_nao_cobra_cobrimento():
    # a ponta x = 4 da viga está toda dentro do pilar (furo = face inteira) e a face x = 4 do pilar tem o furo
    # 20 × 50 da viga. Barra de x = 3 a 4,35: cobrimento pela ponta do pilar x = 4,40: 5 − 0,5 = 4,5 cm;
    # pelo fundo: 4 − 0,5 = 3,5 cm. A travessia de x = 4 não conta.
    b = _reta("N2", (3.0, 0.04, 0.04), (4.35, 0.04, 0.04))
    assert oc.cobrimentos([b], [VIGA, PILAR]) == []
    (ponta,) = [f for f in hp.faces(VIGA, [VIGA, PILAR]) if f.normal == pytest.approx((1, 0, 0))]
    assert len(ponta.furos) == 1 and ponta.borda() == []
    (lado,) = [f for f in hp.faces(PILAR, [VIGA, PILAR]) if f.normal == pytest.approx((-1, 0, 0))]
    assert len(lado.furos) == 1
    # barra do pilar a 2 cm da face x = 4, abaixo da viga (z < 0): a face ali é externa → C3 grave de 1,5 cm
    p = _reta("P", (4.02, 0.05, -2.4), (4.02, 0.05, -0.2), bitola=10.0)
    (o,) = oc.cobrimentos([p], [VIGA, PILAR])
    assert o.ids == ("P", "P1") and o.distancia == pytest.approx(0.015)


def test_distancia_a_face_com_furo():
    # face 1 × 1 no plano z = 0 com furo central 0,4 × 0,4; segmento vertical sobre o centro, de z = 0,1 a 1:
    # a projeção cai no furo; o ponto mais perto de R é a borda do furo: √(0,2² + 0,1²)
    f = hp.Face("H", (0, 0, 0), (1, 0, 0), (0, 1, 0), [(0, 0), (1, 0), (1, 1), (0, 1)],
                furos=[[(0.3, 0.3), (0.7, 0.3), (0.7, 0.7), (0.3, 0.7)]])
    assert f.distancia((0.5, 0.5, 0.1), (0.5, 0.5, 1.0)) == pytest.approx((0.2 ** 2 + 0.1 ** 2) ** 0.5)
    # fora do furo: distância ao plano
    assert f.distancia((0.1, 0.1, 0.05), (0.1, 0.1, 1.0)) == pytest.approx(0.05)


@pytest.mark.parametrize("bitola, vertical, dmax, esperado", [
    (10.0, False, 19.0, 0.0228),     # 1,2 × 19 = 22,8 mm > 20 > 10
    (10.0, True, 19.0, 0.020),       # 0,5 × 19 = 9,5 < 20
    (25.0, True, 19.0, 0.025),       # ø 25 mm manda
    (10.0, False, 9.5, 0.020),       # 1,2 × 9,5 = 11,4 < 20
])
def test_espacamento_minimo_nbr_6118_18_3_2_2(bitola, vertical, dmax, esperado):
    assert oc.espacamento_minimo(bitola, vertical, dmax) == pytest.approx(esperado)


def test_c2_horizontal_e_vertical():
    # duas ø10 lado a lado, eixos a 3 cm: livre 2,0 cm < 2,28 cm (horizontal, dmax 19) → C2 média
    a = _reta("A", (0.05, 0.04, 0.04), (3.95, 0.04, 0.04))
    b = _reta("B", (0.05, 0.07, 0.04), (3.95, 0.07, 0.04))
    (o,) = oc.espacamentos([a, b])
    assert (o.classe, o.severidade, o.ids) == ("C2", "media", ("A", "B"))
    assert o.distancia == pytest.approx(0.020) and o.limite == pytest.approx(0.0228)
    # uma sobre a outra, eixos a 3 cm: livre 2,0 cm ≥ 2,0 cm (vertical) → sem aviso
    c = _reta("C", (0.05, 0.04, 0.07), (3.95, 0.04, 0.07))
    assert oc.espacamentos([a, c]) == []
    # a 3,2 cm na horizontal: livre 2,2 cm < 2,28 ainda avisa; a 3,3 cm (livre 2,3) não
    assert len(oc.espacamentos([a, _reta("D", (0.05, 0.072, 0.04), (3.95, 0.072, 0.04))])) == 1
    assert oc.espacamentos([a, _reta("E", (0.05, 0.073, 0.04), (3.95, 0.073, 0.04))]) == []


def test_c2_ignora_estribo_emenda_e_barras_sem_sobreposicao():
    a = _reta("A", (0.0, 0.04, 0.04), (2.0, 0.04, 0.04))
    b = _reta("B", (1.5, 0.06, 0.04), (3.5, 0.06, 0.04))           # emenda: 50 cm de traspasse, eixos a 2 cm
    assert len(oc.espacamentos([a, b])) == 1
    assert oc.espacamentos([a, b], contatos=[("A", "B")]) == []
    longe = _reta("L", (2.5, 0.06, 0.04), (3.5, 0.06, 0.04))       # alinhada depois da ponta: sem sobreposição
    assert oc.espacamentos([a, longe]) == []
    est = _reta("E", (1.0, 0.0, 0.0), (1.0, 0.2, 0.0), bitola=5.0, papel="estribo")
    assert oc.espacamentos([a, est]) == []


def test_c3_mede_ate_a_face_de_outro_hospedeiro_colado():
    # revisão do P.4b: laje 2 × 2 m, 10 cm (z 0 a 0,10), com capa de 2 cm por cima (z 0,10 a 0,12). Barra ø10 com o
    # eixo em z = 0,095: o topo da laje é interno; a face externa é o topo da capa. 0,12 − 0,095 − 0,005 = 20 mm
    laje = hp.Prisma("L", contorno=((0, 0), (2, 0), (2, 2), (0, 2)), comprimento=0.10)
    capa = hp.Prisma("C", contorno=((0, 0), (2, 0), (2, 2), (0, 2)), comprimento=0.02, origem=(0, 0, 0.10))
    b = _reta("N", (0.1, 1.0, 0.095), (1.9, 1.0, 0.095))
    (o,) = oc.cobrimentos([b], [laje, capa])
    assert (o.severidade, o.ids) == ("grave", ("N", "L")) and o.distancia == pytest.approx(0.020)
