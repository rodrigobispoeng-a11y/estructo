"""P.4a: barra 3D com dobras, distância exata entre trechos, índice espacial e interpenetração C1 (PLANEJAMENTO 12).

Oráculos à mão em cada teste; nenhum valor tirado do código.
"""
import math
import random

import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import distancia as dist
from estructo.colisao import indice
from estructo.colisao import ocorrencias as oc
from estructo.desenho.ferro_desenho import Ferro


# --- distância entre segmentos ------------------------------------------------------------------------------------
@pytest.mark.parametrize("s1, s2, esperado", [
    # reversas (cruzam em planta, 2 cm de desnível): a distância é o desnível
    (((0, 0, 0), (1, 0, 0)), ((0.5, -1, 0.02), (0.5, 1, 0.02)), 0.02),
    # paralelas com sobreposição, afastadas 3 cm
    (((0, 0, 0), (1, 0, 0)), ((0.5, 0.03, 0), (2, 0.03, 0)), 0.03),
    # pontas mais próximas: (1,0,0) e (2,1,0), √2
    (((0, 0, 0), (1, 0, 0)), ((2, 1, 0), (3, 1, 0)), math.sqrt(2)),
    # segmento degenerado (ponto) acima do meio do outro
    (((0, 0, 0), (1, 0, 0)), ((0.3, 0, 0.4), (0.3, 0, 0.4)), 0.4),
    # colineares sem sobreposição: vão de 0,5
    (((0, 0, 0), (1, 0, 0)), ((1.5, 0, 0), (3, 0, 0)), 0.5),
])
def test_distancia_entre_segmentos(s1, s2, esperado):
    d, c1, c2 = dist.segmentos(*s1, *s2)
    assert d == pytest.approx(esperado, abs=1e-12)
    assert math.dist(c1, c2) == pytest.approx(d, abs=1e-12)


# --- curva da barra -----------------------------------------------------------------------------------------------
def _l_bar(id_="L", bitola=10.0, pino=None):
    # 1,00 m em x e 0,50 m subindo em z; dobra de 90° no canto (1, 0, 0)
    return b3.Barra3D(id=id_, pontos=((0, 0, 0), (1, 0, 0), (1, 0, 0.5)), bitola=bitola, aco="50A", pino=pino)


def test_comprimento_desenvolvido_da_barra_em_l():
    # ø10 CA-50: pino 5ø = 50 mm (NBR 6118:2023 9.4.2.3); raio no eixo r = 25 + 5 = 30 mm
    # desenvolvido = 1,50 − 2·r·tan(45°) + r·π/2 = 1,50 − 0,060 + 0,047124 = 1,487124 m
    b = _l_bar()
    assert b3.raio_dobra(b) == pytest.approx(0.030)
    assert b3.comprimento_desenvolvido(b) == pytest.approx(1.5 - 0.06 + 0.03 * math.pi / 2, abs=1e-12)
    trechos = b3.curva(b)
    assert [type(t).__name__ for t in trechos] == ["Reto", "Arco", "Reto"]
    assert trechos[0].fim == pytest.approx((0.97, 0, 0))            # recuo de r·tan 45° = 3 cm antes do canto
    assert trechos[2].inicio == pytest.approx((1, 0, 0.03))
    assert trechos[1].centro == pytest.approx((0.97, 0, 0.03))


def test_arco_em_cordas_com_erro_declarado():
    # r = 30 mm, θ = 90°, flecha máxima 0,5 mm: Δ/2 ≤ acos(1 − 0,5/30) = 0,18286 rad → Δ ≤ 0,36572 rad
    # n = ceil((π/2)/0,36572) = ceil(4,295) = 5 cordas
    b = _l_bar()
    caps = b3.capsulas(b, erro_corda=0.0005)
    arco = [c for c in caps if c.trecho == 1]
    assert len(arco) == 5
    centro = (0.97, 0, 0.03)
    for c in arco:
        assert math.dist(c.a, centro) == pytest.approx(0.03) and math.dist(c.b, centro) == pytest.approx(0.03)
    flecha = 0.03 * (1 - math.cos(math.pi / 2 / 5 / 2))
    assert flecha <= 0.0005
    # raio da cápsula da corda = raio envolvente + flecha (conservador: a cápsula cobre o arco)
    assert arco[0].raio == pytest.approx(0.0115 / 2 + flecha)
    assert [c.trecho for c in caps if c.trecho != 1] == [0, 2]


def test_barra_fechada_dobra_em_todos_os_cantos():
    # estribo 20 × 40 cm (eixo), ø5 CA-60: pino 3ø = 15 mm → r = 7,5 + 2,5 = 10 mm
    # desenvolvido = 1,20 − 4·2·0,010 + 4·0,010·π/2 = 1,20 − 0,08 + 0,062832 = 1,182832 m
    b = b3.Barra3D(id="E", pontos=((0, 0, 0), (0.2, 0, 0), (0.2, 0.4, 0), (0, 0.4, 0)), bitola=5.0, aco="60A",
                   uso="estribo", fechada=True, papel="estribo")
    assert b3.comprimento_desenvolvido(b) == pytest.approx(1.2 - 0.08 + 0.04 * math.pi / 2, abs=1e-12)
    assert [type(t).__name__ for t in b3.curva(b)] == ["Reto", "Arco"] * 4


def test_envolvente_e_hipotese_declarada():
    # D-150: sem tabela de fabricante, envolvente = 1,15 × nominal (hipótese a confirmar, configurável)
    assert b3.diametro_envolvente(10.0) == pytest.approx(11.5)
    assert b3.diametro_envolvente(10.0, {"10": 11.6}) == pytest.approx(11.6)      # chave em texto (arquivo)
    assert b3.diametro_envolvente(10.0, {10.0: 11.6}) == pytest.approx(11.6)
    assert b3.Barra3D(id="x", pontos=((0, 0, 0), (1, 0, 0)), bitola=12.5, envolvente=13.9).diametro(True) == 13.9


def test_ferro_do_desenho_vai_para_o_plano():
    # o mesmo ferro do documento 2D, posto no plano xz com origem (2, 3, 0): (u, v) → (2 + u, 3, v)
    f = Ferro(pontos=[(0.0, 0.0), (1.0, 0.0), (1.0, 0.5)], bitola=10.0, aco="50A", marca=4)
    b = b3.de_ferro(f, id="F4", origem=(2, 3, 0), eixo_u=(1, 0, 0), eixo_v=(0, 0, 1))
    assert [x for p in b.pontos for x in p] == pytest.approx([2, 3, 0, 3, 3, 0, 3, 3, 0.5])
    assert (b.bitola, b.aco, b.marca) == (10.0, "50A", 4)


# --- interpenetração (C1) ------------------------------------------------------------------------------------------
def _reta(id_, a, b, bitola=10.0, papel="longitudinal"):
    return b3.Barra3D(id=id_, pontos=(a, b), bitola=bitola, papel=papel)


def test_c1_barras_cruzadas_com_diametro_envolvente():
    # ø10 × ø10, envolvente 11,5 mm: soma dos raios 11,5 mm. Eixos a 10 mm → interpenetra; a 12 mm → livre
    a = _reta("A", (0, 0, 0), (1, 0, 0))
    perto = _reta("B", (0.5, -0.5, 0.010), (0.5, 0.5, 0.010))
    longe = _reta("C", (0.7, -0.5, 0.012), (0.7, 0.5, 0.012))
    (o,) = oc.interpenetracoes([a, perto, longe])
    assert (o.classe, o.severidade, set(o.ids)) == ("C1", "grave", {"A", "B"})
    assert o.distancia == pytest.approx(0.010) and o.limite == pytest.approx(0.0115)
    assert o.ponto == pytest.approx((0.5, 0, 0.005))


def test_c1_no_arco_da_dobra():
    # barra ao longo de y passando a g da metade do arco, na direção (1, 0, −1)/√2, para fora da curva.
    # Meio do arco no eixo: centro + r·(1, 0, −1)/√2 = (0,97 + 0,021213, 0, 0,03 − 0,021213).
    # Com 5 cordas, o meio do arco é o meio da 3ª corda: a corda fica a flecha s para dentro e a cápsula tem raio
    # envolvente/2 + s, então a folga efetiva é g. Limite = 11,5 mm (ø10 + ø10 envolventes).
    k = 1 / math.sqrt(2)
    meio = (0.97 + 0.03 * k, 0.0, 0.03 - 0.03 * k)

    def passando(g):
        c = (meio[0] + g * k, 0.0, meio[2] - g * k)
        return _reta("Y", (c[0], -0.3, c[2]), (c[0], 0.3, c[2]))

    assert oc.interpenetracoes([_l_bar(), passando(0.0120)]) == []
    (o,) = oc.interpenetracoes([_l_bar(), passando(0.0105)])
    assert o.distancia == pytest.approx(0.0105, abs=1e-9)


def test_estribo_envolvendo_longitudinal_nao_e_colisao():
    # papel estribo × longitudinal (PLANEJAMENTO 12.2): contato esperado; só conta a interpenetração nominal.
    # ø5 + ø10 nominais: 2,5 + 5 = 7,5 mm. Eixos a 7,5 mm → encostados, sem aviso; a 6 mm → C1
    est_ok = _reta("E1", (0, -0.5, 0.0075), (0, 0.5, 0.0075), bitola=5.0, papel="estribo")
    est_mal = _reta("E2", (0.5, -0.5, 0.006), (0.5, 0.5, 0.006), bitola=5.0, papel="estribo")
    lon = _reta("L", (-0.2, 0, 0), (1, 0, 0))
    (o,) = oc.interpenetracoes([lon, est_ok, est_mal])
    assert set(o.ids) == {"L", "E2"} and o.limite == pytest.approx(0.0075)


def test_contato_declarado_emenda_ou_feixe():
    # emenda por traspasse: barras encostadas (eixos a 10 mm, ø10) declaradas como par em contato
    a = _reta("A", (0, 0, 0), (1, 0, 0))
    b = _reta("B", (0.6, 0.010, 0), (1.6, 0.010, 0))
    assert len(oc.interpenetracoes([a, b])) == 1
    assert oc.interpenetracoes([a, b], contatos=[("A", "B")]) == []


def test_mesma_barra_nao_colide_consigo():
    assert oc.interpenetracoes([_l_bar()]) == []


# --- índice espacial -----------------------------------------------------------------------------------------------
def test_indice_acha_os_mesmos_pares_que_a_forca_bruta():
    rnd = random.Random(7)
    caps = []
    for k in range(120):
        p = (rnd.uniform(0, 2), rnd.uniform(0, 2), rnd.uniform(0, 2))
        q = (p[0] + rnd.uniform(-0.3, 0.3), p[1] + rnd.uniform(-0.3, 0.3), p[2] + rnd.uniform(-0.3, 0.3))
        caps.append(b3.Capsula(a=p, b=q, raio=rnd.uniform(0.003, 0.02), barra=f"B{k}", trecho=0))
    bruta = {(i, j) for i in range(len(caps)) for j in range(i + 1, len(caps))
             if dist.segmentos(caps[i].a, caps[i].b, caps[j].a, caps[j].b)[0] < caps[i].raio + caps[j].raio}
    candidatos = set(indice.pares_candidatos(caps))
    assert bruta <= candidatos                       # nenhum par real fica de fora
    assert len(candidatos) < len(caps) * (len(caps) - 1) // 2 / 5   # e o índice poda a maioria


def test_indice_com_folga():
    # dois pontos a 5 cm (raio zero): sem folga não tocam; com folga de 6 cm, sim (folga entre superfícies)
    caps = [b3.Capsula((0, 0, 0), (0, 0, 0), 0.0, "A", 0), b3.Capsula((0.05, 0, 0), (0.05, 0, 0), 0.0, "B", 0)]
    assert indice.pares_candidatos(caps) == []
    assert indice.pares_candidatos(caps, folga=0.06) == [(0, 1)]
    assert indice.pares_candidatos(caps, folga=0.04) == []
