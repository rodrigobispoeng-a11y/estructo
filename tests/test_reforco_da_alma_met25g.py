"""MET.25g: a chapa de reforço (NBR 8800:2024, 5.7.7.2) e o enrijecedor diagonal (5.7.7.3) na alma do pilar, e a resistência do próprio enrijecedor
transversal (5.7.9.1 a 5.7.9.4), com as contas à mão.

HP 250 × 62,0: d 246, bf 256, tw 10,5, tf 10,7 mm, raio 12,0; entre as mesas, 224,6 mm; h = 200,6 mm. W 310 × 38,7: braço 300,3 mm. fy = 345, fu = 450 MPa.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_alma_do_pilar_met25f import BRACO, VRD, _paineis
from test_ligacoes_do_projeto_met29 import _balanco
from test_soldas_do_modelo_met25b import ESCOAMENTO, FLEXAO, HP, R_HP, _do_par, _enrijecido, _ret, _soldar, _verificador_falso

from estructo.aco import forcas_localizadas as fl
from estructo.aco import relatorio as ra
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao, secao_i
from estructo.aplicacoes import alma_do_pilar as ap
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import pecas_soldadas as ps

A = aco("ASTM A572 Gr. 50")
VAO = 0.2246                                                              # m, entre as mesas do pilar
FILETE = 0.6 * 485 / math.sqrt(2) / 1.35                                  # kN/m por mm de perna: 152,4
Z = 3.5


def _chi(area, inercia, L) -> float:
    """5.3.3 à mão: mm², mm⁴, mm."""
    lambda0 = math.sqrt(area * 345 * L ** 2 / (math.pi ** 2 * 200e3 * inercia))
    assert lambda0 < 1.5
    return 0.658 ** lambda0 ** 2


# --- as contas ----------------------------------------------------------------------------------------------------------
def test_chapa_de_reforco_sozinha():
    # 224,6 / 9,5 = 23,6 < λp = 61,2: escoa. 0,60·345·224,6·9,5/1,1 = 401,5 kN
    v, _p = fl.chapa_de_reforco(VAO, 0.0095, A, math.inf)
    assert v == pytest.approx(0.6 * 345 * 224.6 * 9.5 / 1.1 / 1000) == pytest.approx(401.5, abs=0.1)
    # um filete de 6 mm em cada mesa: 914,5 kN/m · 0,2246 m = 205,4 kN
    v, passos = fl.chapa_de_reforco(VAO, 0.0095, A, 6 * FILETE)
    assert v == pytest.approx(205.4, abs=0.1) and [p.simbolo for p in passos] == ["VRd da chapa", "Solda nas mesas"]
    # chapa fina e alta: 600/8 = 75, entre 61,2 e 76,2
    v, _p = fl.chapa_de_reforco(0.6, 0.008, A, math.inf)
    assert v == pytest.approx(0.6 * 345 * 600 * 8 / 1.1 / 1000 * 1.10 * math.sqrt(5.34 * 200e3 / 345) / 75)


def test_enrijecedor_diagonal_sozinho():
    b, t, L = 110, 12.5, 370.0                                            # b/t = 8,8 < 13,5: inteira
    inercia = t * (115.25 ** 3 - 5.25 ** 3) / 3
    n = _chi(b * t, inercia, 0.75 * L) * b * t * 345 / 1.1 / 1000
    v, _p = fl.enrijecedor_diagonal(0.110, 0.0125, 0.370, 0.6, 0.0105, A, math.inf)
    assert v == pytest.approx(0.6 * n) and 0.95 * b * t * 345 / 1100 < n < b * t * 345 / 1100
    assert fl.enrijecedor_diagonal(0.110, 0.0125, 0.370, 0.6, 0.0105, A, 500.0)[0] == pytest.approx(0.6 * 250.0)          # meia solda


def test_reforco_soma_na_alma_e_a_normal_reduz_tudo():
    s = secao(HP)
    npl = 7960 * 345 / 1000
    r = (fl.Reforco(ap.CHAPA, 300.0), fl.Reforco(ap.DIAGONAL, motivo="x"))
    assert fl.cisalhamento_do_painel(s, A, 1.0, 0.0, reforcos=r).rd == pytest.approx(VRD + 300.0)
    assert fl.cisalhamento_do_painel(s, A, 1.0, 0.6 * npl, reforcos=r).rd == pytest.approx(0.8 * (VRD + 300.0), rel=1e-3)


def test_tracao_do_enrijecedor():
    # 110 × 9,5: bruta 1.045·345/1,1 = 327,8 kN; com 98 mm na mesa, 931·450/1,35 = 310,3 kN
    c = fl.tracao_do_enrijecedor(0.110, 0.098, 0.0095, A, 100.0)
    assert (c.sd, c.rd, c.item) == (100.0, pytest.approx(931 * 450 / 1.35 / 1000), "5.7.9.1")
    assert fl.tracao_do_enrijecedor(0.110, 0.110, 0.0095, A, 100.0).rd == pytest.approx(1045 * 345 / 1.1 / 1000)


@pytest.mark.parametrize("lados,extremidade", [(2, False), (2, True), (1, False)])
def test_compressao_do_enrijecedor(lados, extremidade):
    s = secao(HP)
    faixa = (12 if extremidade else 25) * 10.5                            # 262,5 mm ou 126
    area = lados * 110 * 9.5 + faixa * 10.5
    inercia = lados * 9.5 * (115.25 ** 3 - 5.25 ** 3) / 3 + faixa * 10.5 ** 3 / 12
    h = 246 - 2 * 10.7 - 2000 * R_HP
    c = fl.compressao_do_enrijecedor(0.110, 0.0095, lados, s, A, 500.0, extremidade)
    assert c.rd == pytest.approx(_chi(area, inercia, 0.75 * h) * area * 345 / 1.1 / 1000, rel=2e-3) and c.item == "5.7.9.4"


def test_enrijecedor_esbelto_perde_largura():
    """b/t = 20: acima de 0,56·√(E/fy) = 13,48, vale a largura efetiva da 5.3.4.2 (AL: c1 0,22, c2 1,49)."""
    s = secao_i(0.500, 0.300, 0.0063, 0.0125)
    c = fl.compressao_do_enrijecedor(0.120, 0.006, 2, s, A, 1.0, False)
    faixa = 25 * 6.3
    area = 2 * 120 * 6 + faixa * 6.3
    chi = _chi(area, 2 * 6 * (123.15 ** 3 - 3.15 ** 3) / 3 + faixa * 6.3 ** 3 / 12, 0.75 * 475)
    raiz = 1.49 * 0.56 * math.sqrt(200e3 / 345) / 20 / math.sqrt(chi)
    bef = 120 * (1 - 0.22 * raiz) * raiz
    assert bef < 115 and c.rd == pytest.approx(chi * (area - 2 * (120 - bef) * 6) * 345 / 1.1 / 1000)


def test_altura_minima_do_enrijecedor():
    s = secao(HP)
    for comprimida, superados, item, minima in ((False, ("5.7.2",), "5.7.9.1", 112.3), (True, ("5.7.3", "5.7.4"), "5.7.9.2", 168.45),
                                                (True, ("5.7.3", "5.7.6"), "5.7.9.3", 221.6), (True, None, "5.7.9.3", 221.6)):
        c = fl.altura_do_enrijecedor(0.170, s, comprimida, superados)
        assert (c.item, c.rd, c.disposicao) == (item, pytest.approx(minima), True) and c.ok is (minima < 170)


# --- a alma no modelo ---------------------------------------------------------------------------------------------------
def _no(carga: float = 60.0):
    g, b, *_ = _balanco(1.0, carga)
    return g, b, g.e.pilares[0]


def _chapas(g, pilar, lados=(1, -1), y=0.030, altura=0.62, t=12.5, vao=VAO, z=Z, **solda):
    """Chapas de reforço com o meio a `y` do meio da alma, fora do raio do pilar."""
    for k in lados:
        c = _ret(f"RA{k}", (0.0, k * y, z), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), vao, altura, t)
        c.aco = A.nome
        g.e.chapas_metalicas.append(c)
        _soldar(g, pilar.id, c.id, **{"perna": 8.0, **solda})


def test_duas_chapas_de_reforco_somam_na_alma():
    g, _b, pilar = _no()
    [antes] = _paineis(g)
    assert antes.situacao == sm.NAO_ATENDE and antes.reforcos == () and antes.conferencias[0].rd == pytest.approx(VRD)
    _chapas(g, pilar)
    [x] = _paineis(g)
    # a chapa resiste 528,3 kN, e o filete de 8 mm de fora, em cada mesa, 1.219 kN/m · 0,2246 = 273,8
    cada = 8 * FILETE * VAO
    assert cada == pytest.approx(273.8, abs=0.2) and x.conferencias[0].sd == pytest.approx(antes.conferencias[0].sd)
    assert x.conferencias[0].rd == pytest.approx(VRD + 2 * cada, rel=1e-3) and x.situacao == sm.ATENDE
    # com penetração total, governa a chapa
    for s in g.e.soldas_metalicas:
        s.tipo = ps.TOTAL
    [x] = _paineis(g)
    assert x.conferencias[0].rd == pytest.approx(VRD + 2 * 0.6 * 345 * 224.6 * 12.5 / 1.1 / 1000, rel=1e-3)
    assert "Chapa de reforço, " in ra._quadro_da_alma(g.e, [x]) and ra.avisos_da_alma(g.e, [x]) == []


@pytest.mark.parametrize("mais,motivo", [
    ({"lados": (1,)}, ap.UM_LADO),
    ({"altura": 0.58}, ap.CURTA),                                         # 300,3 + 2·150 = 600,3 mm
    ({"y": 0.0115}, ap.SOLTA),                                            # colada na alma, cai no raio do pilar
    ({"vao": 0.200}, ap.SOLTA), ({"y": 0.110}, ap.LONGE)])
def test_chapa_fora_da_norma_nao_conta_e_diz_por_que(mais, motivo):
    g, _b, pilar = _no()
    _chapas(g, pilar, **mais)
    [x] = _paineis(g)
    assert x.situacao == sm.NAO_ATENDE and x.conferencias[0].rd == pytest.approx(VRD)
    assert [(r.nome, r.vrd, r.motivo) for r in x.reforcos] == [(ap.CHAPA, 0, motivo)]
    [a] = ra.avisos_da_alma(g.e, [x])
    assert a.codigo == ra.ALMA_NAO_ATENDE and a.mensagem.endswith(f"A chapa de reforço não entra na conta: {motivo}.")


@pytest.mark.parametrize("tipo", [ps.FILETE, ps.TOTAL])
@pytest.mark.parametrize("estrago", ["furo", "C"])
def test_chapa_vazada_nao_conta(tipo, estrago):
    g, _b, pilar = _no()
    _chapas(g, pilar, tipo=tipo)
    for c in g.e.chapas_metalicas:
        if estrago == "furo":
            c.furos = [(0.0, 0.0, 180.0)]
        else:                                                             # 40 mm de largura no painel
            a, b = VAO / 2, 0.31
            c.contorno = [(-a, -b), (a, -b), (a, -0.2), (0.04 - a, -0.2), (0.04 - a, 0.2), (a, 0.2), (a, b), (-a, b)]
    [x] = _paineis(g)
    assert x.situacao == sm.NAO_ATENDE and x.conferencias[0].rd == pytest.approx(VRD) and x.reforcos[0].motivo == ap.VAZADA


def test_ligacao_por_fora_da_mesa_nao_e_reforco():
    g, _b, pilar = _no()
    c = _ret("CS", (0.123 + 0.105, 0.0, Z), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.210, 0.25, 9.5)
    g.e.chapas_metalicas.append(c)
    _soldar(g, pilar.id, c.id, perna=6.0)
    [x] = _paineis(g)
    assert x.reforcos == () and "Reforce a alma" in ra.avisos_da_alma(g.e, [x])[0].mensagem


def test_lados_diferentes_contam_duas_vezes_o_mais_fraco():
    g, _b, pilar = _no()
    _chapas(g, pilar, (1,), perna=8.0)
    _chapas(g, pilar, (-1,), perna=6.0)
    [x] = _paineis(g)
    assert x.conferencias[0].rd == pytest.approx(VRD + 2 * 6 * FILETE * VAO, rel=1e-3)


def test_reforco_nao_aparece_se_a_alma_basta():
    g, _b, pilar = _no(5.0)
    _chapas(g, pilar, (1,))
    [x] = _paineis(g)
    assert x.situacao == sm.ATENDE and x.reforcos == ()


def _diagonais(g, pilar, lados=(1, -1), t=12.5, b=0.110, dz=BRACO, perna=8.0):
    """Do encontro da mesa de baixo com uma mesa do pilar ao da de cima com a outra."""
    L = math.hypot(VAO, dz)
    for k in lados:
        c = _ret(f"D{k}", (0.0, k * (0.00525 + b / 2), Z), (0.0, 1.0, 0.0), (VAO / L, 0.0, dz / L), b, L, t)
        c.aco = A.nome
        g.e.chapas_metalicas.append(c)
        _soldar(g, pilar.id, c.id, perna=perna, lados=ps.DOIS_LADOS)
    return L


def test_enrijecedores_diagonais_levam_a_componente_deles():
    g, _b, pilar = _no()
    L = _diagonais(g, pilar, perna=10.0)                                  # com 8 mm governa a meia solda
    [x] = _paineis(g)
    # a força da diagonal inclinada de θ com a horizontal: V = N·cos θ, cos θ = 224,6/375,0 = 0,599
    b, t = 110, 12.5
    n = _chi(b * t, t * (115.25 ** 3 - 5.25 ** 3) / 3, 750 * L) * b * t * 345 / 1.1 / 1000
    assert VAO / L == pytest.approx(0.599, abs=1e-3)
    [r] = x.reforcos
    assert r.nome == ap.DIAGONAL and r.vrd == pytest.approx(2 * n * VAO / L, rel=1e-3)
    assert x.conferencias[0].rd == pytest.approx(VRD + r.vrd)


def test_diagonal_furada_conta_pelo_que_sobra():
    g, _b, pilar = _no()
    L = _diagonais(g, pilar, perna=10.0)
    for c in g.e.chapas_metalicas:
        c.furos = [(0.0, 0.0, 90.0)]                                      # sobram 20 mm
    [x] = _paineis(g)
    t = 12.5
    n = _chi(20 * t, t * (25.25 ** 3 - 5.25 ** 3) / 3, 750 * L) * 20 * t * 345 / 1.1 / 1000
    assert x.reforcos[0].vrd == pytest.approx(2 * n * VAO / L, rel=0.01)


@pytest.mark.parametrize("mais,motivo", [({"lados": (-1,)}, ap.UM_LADO), ({"dz": 0.15}, ap.INCOMPLETO), ({"b": 0.060}, ap.SEM_MEDIDAS), ({"t": 5.0}, ap.SEM_MEDIDAS)])
def test_diagonal_fora_da_norma_nao_conta(mais, motivo):
    g, _b, pilar = _no()
    _diagonais(g, pilar, **mais)
    [x] = _paineis(g)
    assert x.situacao == sm.NAO_ATENDE and [(r.nome, r.motivo) for r in x.reforcos] == [(ap.DIAGONAL, motivo)]
    assert "O enrijecedor diagonal não entra na conta" in ra.avisos_da_alma(g.e, [x])[0].mensagem


def test_diagonal_grossa_cuja_quina_passa_da_mesa():
    g, _b, pilar = _no()
    L = _diagonais(g, pilar, t=19.0, perna=16.0)
    [x] = _paineis(g)
    n = _chi(110 * 19, 19 * (115.25 ** 3 - 5.25 ** 3) / 3, 750 * L) * 110 * 19 * 345 / 1.1 / 1000
    assert x.reforcos[0].vrd == pytest.approx(2 * n * VAO / L, rel=1e-3) and x.situacao == sm.ATENDE


def test_diagonal_para_o_outro_lado_e_com_solda_fraca():
    g, _b, pilar = _no()
    L = _diagonais(g, pilar, dz=-BRACO, perna=3.0)
    [x] = _paineis(g)
    # os cordões são os da alma, dos dois lados da chapa, com o comprimento que ela tem na parte plana da alma; metade leva a força para dentro
    [r] = x.reforcos
    cheio = 2 * 3 * FILETE * L
    assert 0.75 * cheio * VAO / L < r.vrd < cheio * VAO / L


# --- o enrijecedor no modelo ----------------------------------------------------------------------------------------------
def _conta(feita, titulo):
    return next(c for c in feita.conferencias if c.titulo == titulo)


def test_enrijecedor_tracionado_leva_a_diferenca():
    g, b, s, _altura = _enrijecido()
    a = aco(g.e.chapas_metalicas[0].aco)
    for x in _do_par(g, b, s, 120.0):
        c = _conta(x, "Tração do enrijecedor")
        assert c.sd == pytest.approx((120 / BRACO + 10.0 - FLEXAO) / 2, rel=1e-3)
        assert c.rd == pytest.approx(min(110 * a.fy / 1.1, (110 - 1000 * R_HP) * a.fu / 1.35) * 9.5 / 1000, rel=2e-3)
        assert x.situacao == sm.ATENDE and _conta(x, "Altura mínima do enrijecedor").item == "5.7.9.1"
        fortes = [c.aproveitamento for c in x.conferencias if not c.disposicao]
        assert fortes == sorted(fortes, reverse=True)


def test_enrijecedor_comprimido_leva_a_forca_inteira():
    g, b, s, _altura = _enrijecido()
    x = _do_par(g, b, s, -180.0, 0.0)[0]                                  # 599,4 kN: passa do escoamento da alma e não do enrugamento
    c = _conta(x, "Compressão do enrijecedor com a faixa da alma")
    assert ESCOAMENTO < c.sd == pytest.approx(180 / BRACO, rel=2e-3) and _conta(x, "Altura mínima do enrijecedor").item == "5.7.9.2"


def test_enrijecedor_que_nao_aguenta_a_tracao():
    g, b, s, _altura = _enrijecido()
    a = aco(g.e.chapas_metalicas[0].aco)
    s.perna = 16.0
    x = _do_par(g, b, s, 300.0)[0]                                        # 999 + 10 − 224,4 = 784,6 kN: 392,3 em cada
    c = _conta(x, "Tração do enrijecedor")
    assert not c.ok and x.situacao == sm.NAO_ATENDE and c.rd < 110 * 9.5 * a.fu / 1.35 / 1000


def test_enrijecedor_de_um_lado_so():
    g, b, s, _altura = _enrijecido()
    s.secundarias = s.secundarias[:1]
    [x] = _do_par(g, b, s, 120.0)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, sm.UM_LADO_SO)
    [x] = _do_par(g, b, s, 60.0)                                          # o pilar resiste sozinho: nada a cobrar
    assert x.motivo == sm.DISPENSADO


def test_cada_lado_na_sua_solda_ainda_e_um_par():
    g, b, s, _altura = _enrijecido()
    juntas = [x.conferencias[0] for x in _do_par(g, b, s, 120.0)]
    outra = s.secundarias.pop()
    _soldar(g, s.principal, outra, perna=6.0, lados=ps.CONTORNO)
    [x] = _do_par(g, b, s, 120.0)
    assert x.situacao == sm.ATENDE and x.conferencias[0].sd == pytest.approx(juntas[0].sd)


def test_enrijecedor_de_meia_altura():
    """80 mm soldados na mesa da viga: a tração pede metade de 224,6 mm."""
    g, b, s, _altura = _enrijecido()
    for c in g.e.chapas_metalicas:
        c.contorno = [(u, v if v > 0 else 0.1123 - 0.080) for u, v in c.contorno]
    vistas = [x for x in _verificador_falso(g, {b.id: ([20.0, 0.0, -50.0], [0.0, 120.0, 0.0])}).todas_as_soldas() if x.solda_id == s.id]
    for x in vistas:
        c = _conta(x, "Altura mínima do enrijecedor")
        assert (c.sd, c.rd) == pytest.approx((80.0, 112.3), abs=0.1) and x.situacao == sm.NAO_ATENDE
    assert len(vistas) == 2 and np.isfinite(vistas[0].aproveitamento)


def test_chapa_na_face_de_fora_nao_faz_par_com_o_enrijecedor():
    """A chapa da mesa da viga, soldada por fora do pilar na mesma altura, não é o enrijecedor do outro lado da alma."""
    for y in (-0.003, 0.0, 0.003):
        g, b, s, _altura = _enrijecido()
        s.secundarias = s.secundarias[:1]
        c = _ret("CM", (0.123 + 0.1, y, Z + 0.160), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), 0.20, 0.15, 9.5)
        g.e.chapas_metalicas.append(c)
        _soldar(g, s.principal, c.id, perna=6.0, lados=ps.DOIS_LADOS)
        [x] = _do_par(g, b, s, 120.0)
        assert (x.situacao, x.motivo) == (sm.SEM_CONTA, sm.UM_LADO_SO)


def test_enrijecedor_furado():
    g, b, s, _altura = _enrijecido()
    a = aco(g.e.chapas_metalicas[0].aco)
    cheia = _conta(_do_par(g, b, s, -180.0, 0.0)[0], "Compressão do enrijecedor com a faixa da alma").rd
    for c in g.e.chapas_metalicas:
        c.furos = [(0.0, 0.0, 90.0)]                                      # sobram 20 × 9,5 mm
    x = _do_par(g, b, s, 120.0)[0]
    assert x.situacao == sm.NAO_ATENDE
    assert _conta(x, "Tração do enrijecedor").rd == pytest.approx(min(a.fy / 1.1, a.fu / 1.35) * 20 * 9.5 / 1000, rel=0.02)
    assert _conta(_do_par(g, b, s, -180.0, 0.0)[0], "Compressão do enrijecedor com a faixa da alma").rd < 0.75 * cheia
