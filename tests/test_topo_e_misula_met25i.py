"""MET.25i: a chapa de topo do pilar como enrijecedor da mesa de cima da viga (NBR 8800:2024, 5.7.9; D-3924) e a mísula na força das mesas (D-3925), com as contas à mão.

HP 250 × 62,0: d 246, bf 256, tw 10,5, tf 10,7 mm, raio 12,0. W 310 × 38,7: d 310, bf 165, tw 5,8, tf 9,7 mm. fy = 345 e fu = 450 MPa; chapas de A36, 250 e 400.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_alma_do_pilar_met25f import BRACO, _limpo, _paineis, _pilar, _q, _viga
from test_reforco_da_alma_met25g import FILETE, _chi, _no
from test_reforco_da_alma_met25h import VS, _enrijecer
from test_soldas_do_modelo_met25b import FACE, FLEXAO, R_HP, _no_portico, _ret, _soldar, _verificador_falso

from estructo.aco import relatorio as ra
from estructo.aplicacoes import alma_do_pilar as ap
from estructo.aplicacoes import misula_no_pilar as mp
from estructo.aplicacoes import soldas_do_modelo as sm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import pecas_soldadas as ps

TOPO = 3.665                                                              # m: o pilar passa 10 mm da mesa de cima da viga, que está a 3,65015
MEIA = 256 / 2 - 10.5 / 2                                                 # mm, da alma à borda da mesa do pilar: 122,75


# --- a chapa de topo ----------------------------------------------------------------------------------------------------
def _com_tampa(carga: float = 40.0, largura=0.276, altura=0.266, t=9.5, y=0.0, x=0.0, topo=TOPO, soldada=True, viga=True, **solda):
    """O pilar até `topo`, a viga soldada nele e a chapa por cima, 10 mm maior que ele de cada lado."""
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, topo)
    b = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), carga)
    if viga:
        _soldar(g, p.id, b.id, tipo=ps.TOTAL)
    c = _ret("CT", (x, y, topo + t / 2000), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), largura, altura, t)
    g.e.chapas_metalicas.append(c)
    if soldada:
        _soldar(g, p.id, c.id, **{"perna": 6.0, "lados": ps.CONTORNO, **solda})
    return g, p, b, c


def _da_tampa(g, b, c, momento: float, normal: float = 0.0):
    return next(x for x in _verificador_falso(g, {b.id: ([normal, 0.0, 0.0], [0.0, momento, 0.0])}).todas_as_soldas() if c.id in x.pecas)


def _conta(x, titulo):
    return next(c for c in x.conferencias if c.titulo == titulo)


def test_tampa_na_tracao():
    """120 kN·m: 399,6 kN na mesa de cima. Na ponta do pilar a mesa dele leva metade da 5.7.2, 112,2 kN, e a chapa recebe os outros 287,4."""
    g, _p, b, c = _com_tampa()
    x = _da_tampa(g, b, c, 120.0)
    sobra = 120 / BRACO - FLEXAO / 2
    assert sobra == pytest.approx(287.4, abs=0.2)
    tracao = _conta(x, "Tração do enrijecedor")
    # cada lado da alma: 122,75 × 9,5 mm; escoa com 265,0 kN antes de romper, 345,5
    assert (tracao.sd, tracao.rd) == (pytest.approx(sobra / 2, rel=2e-3), pytest.approx(MEIA * 9.5 * 250 / 1.1 / 1000, rel=1e-3))
    # os cordões: na mesa, por fora 256, por dentro 2·(122,75 − 12,0) e as pontas 2·10,7 mm; na alma, dois lados de 200,6 mm. O raio de 12,0 fica com a mesa até 5 mm dela,
    # r·(1 − cos φ) = 5, e com a alma daí em diante
    r = 1000 * R_HP
    fi = math.acos(1 - 5 / r)
    na_mesa, na_alma = 256 + 2 * (MEIA - r) + 2 * 10.7 + 2 * r * fi, 2 * (246 - 21.4 - 2 * r) + 4 * r * (math.pi / 2 - fi)
    solda = _conta(x, "Metal da solda")
    assert solda.sd == pytest.approx(1000 * sobra / min(na_mesa, na_alma), rel=0.02) and solda.rd == pytest.approx(6 * FILETE)
    assert [p.valor for p in solda.passos[:2]] == pytest.approx([120 / BRACO, FLEXAO / 2], rel=1e-3)
    altura = _conta(x, "Altura mínima do enrijecedor")
    assert (altura.sd, altura.rd, altura.item) == (pytest.approx(224.6, abs=0.1), pytest.approx(112.3, abs=0.1), "5.7.9.1")
    assert _conta(x, "Largura mínima do enrijecedor").sd == pytest.approx(MEIA)
    assert x.situacao == sm.ATENDE and x.avisos[-1] == f"{sm.DESCONTADA} (flexão local da mesa, 5.7.2)"


def test_tampa_na_compressao():
    """A coluna das duas metades com 12·tw da alma, por estar na ponta do pilar (5.7.9.4), leva a força inteira."""
    g, _p, b, c = _com_tampa()
    x = _da_tampa(g, b, c, -120.0)
    faixa, h = 12 * 10.5, 246 - 21.4 - 2000 * R_HP
    area = 2 * MEIA * 9.5 + faixa * 10.5
    inercia = 9.5 * ((MEIA + 5.25) ** 3 - 5.25 ** 3) * 2 / 3 + faixa * 10.5 ** 3 / 12
    lambda0 = math.sqrt(area * 250 * (0.75 * h) ** 2 / (math.pi ** 2 * 200e3 * inercia))
    feita = _conta(x, "Compressão do enrijecedor com a faixa da alma")
    assert MEIA / 9.5 < 0.56 * math.sqrt(200e3 / 250)                     # 12,9 < 15,8: a chapa conta inteira
    assert feita.sd == pytest.approx(120 / BRACO, rel=2e-3) and feita.rd == pytest.approx(0.658 ** lambda0 ** 2 * area * 250 / 1.1 / 1000, rel=2e-3)
    assert _chi(area, inercia, 0.75 * h) < 1.0


def test_o_lado_mais_estreito_e_o_furo_mandam():
    g, _p, b, c = _com_tampa()
    c.furos = [(0.06, 0.05, 40.0)]                                        # num lado só da alma: sobram 82,75 mm nele
    assert _conta(_da_tampa(g, b, c, 120.0), "Tração do enrijecedor").rd == pytest.approx((MEIA - 40) * 9.5 * 250 / 1100, rel=2e-3)
    g, _p, b, c = _com_tampa(largura=0.200, y=0.020)                      # de −80 a 120 mm
    x = _da_tampa(g, b, c, 120.0)
    assert _conta(x, "Tração do enrijecedor").rd == pytest.approx((80 - 5.25) * 9.5 * 250 / 1100, rel=2e-3)
    assert _conta(x, "Largura mínima do enrijecedor").sd == pytest.approx(74.75) and x.situacao == sm.NAO_ATENDE          # a norma pede 80,1
    g, _p, b, c = _com_tampa(largura=0.128, y=0.064)                      # só de um lado da alma
    x = _da_tampa(g, b, c, 120.0)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, sm.UM_LADO_SO)


@pytest.mark.parametrize("momento", [120.0, -120.0])
def test_tampa_sem_um_canto_na_mesa_carregada(momento):
    """Falta o canto de um lado da alma: a força passaria toda pelo outro."""
    g, _p, b, c = _com_tampa(perna=10.0)
    c.contorno = [(-0.138, -0.133), (0.138, -0.133), (0.138, 0.133), (0.020, 0.133), (0.020, 0.103), (-0.138, 0.103)]
    x = _da_tampa(g, b, c, momento)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, sm.UM_LADO_SO)


def test_tampa_que_encosta_pouco_de_um_lado_na_compressao():
    """Sobram 40 mm além do eixo da alma na mesa carregada: a coluna conta 34,75 mm de cada lado, e não os 122,75 da chapa."""
    g, _p, b, c = _com_tampa(perna=10.0)
    c.contorno = [(-0.138, -0.133), (0.138, -0.133), (0.138, 0.133), (-0.040, 0.133), (-0.040, 0.103), (-0.138, 0.103)]
    feita = _conta(_da_tampa(g, b, c, -120.0), "Compressão do enrijecedor com a faixa da alma")
    faixa, h, meia = 12 * 10.5, 246 - 21.4 - 2000 * R_HP, 40 - 5.25
    area = 2 * meia * 9.5 + faixa * 10.5
    inercia = 9.5 * ((meia + 5.25) ** 3 - 5.25 ** 3) * 2 / 3 + faixa * 10.5 ** 3 / 12
    lambda0 = math.sqrt(area * 250 * (0.75 * h) ** 2 / (math.pi ** 2 * 200e3 * inercia))
    assert feita.rd == pytest.approx(0.658 ** lambda0 ** 2 * area * 250 / 1.1 / 1000, rel=5e-3)


def test_tampa_do_pilar_tubular_nao_perde_a_forca():
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, TOPO, "TR 200 × 150 × 8,00")
    b = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 40.0)
    _soldar(g, p.id, b.id, tipo=ps.TOTAL)
    c = _ret("CT", (0.0, 0.0, TOPO + 0.00475), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.276, 0.266, 9.5)
    g.e.chapas_metalicas.append(c)
    _soldar(g, p.id, c.id, perna=6.0, lados=ps.CONTORNO)
    x = _da_tampa(g, b, c, 120.0)
    assert (x.situacao, x.motivo) == (sm.SEM_CONTA, sm.OUTRO_PILAR)


def test_pilar_que_resiste_sozinho_dispensa_a_tampa():
    g, _p, b, c = _com_tampa()
    x = _da_tampa(g, b, c, 30.0)                                          # 99,9 kN < 112,2
    assert (x.situacao, x.motivo) == (sm.SEM_ESFORCO, sm.DISPENSADO)


def test_a_mesa_de_cima_fica_com_a_solda_da_tampa():
    """No nó, a mesa de cima não se repete: sem a chapa ela não atende."""
    g, p, _b, c = _com_tampa()
    s = g.e.soldas_metalicas.pop()
    assert [(m.situacao, m.conferencia.item) for m in _paineis(g)[0].mesas] == [(sm.ATENDE, "5.7.3"), (sm.NAO_ATENDE, "5.7.2")]
    g.e.soldas_metalicas.append(s)
    antes = None
    for principal, secundaria in ((p.id, c.id), (c.id, p.id)):            # a ordem das peças na solda não muda a conta
        s.principal, s.secundarias = principal, [secundaria]
        [x] = _paineis(g)
        assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - BRACO / 2]) and x.geral == sm.ATENDE
        [feita] = [q for q in _no_portico(g).todas_as_soldas() if c.id in q.pecas]
        assert feita.situacao == sm.ATENDE
        antes = antes or feita.conferencias
        assert [(q.titulo, round(q.sd, 6)) for q in feita.conferencias] == [(q.titulo, round(q.sd, 6)) for q in antes]


def test_tampa_que_nao_se_conhece_diz_por_que():
    g, *_ = _com_tampa(viga=False)
    assert [m.motivo for m in _paineis(g)[0].mesas] == ["", ap.VIGA_SOLTA]
    # outra viga soldada por cima da chapa: a solda dela leva também a força dessa
    g, _p, _b, c = _com_tampa()
    z = TOPO + 0.0095 + 0.155
    _pilar(g, "B", -1.0, 0.0, z)
    vc = _viga(g, "VC", (-1.0, 0.0, z), (0.1, 0.0, z), 5.0)
    _soldar(g, c.id, vc.id, perna=6.0)
    assert [m.motivo for m in _paineis(g)[0].mesas] == ["", ap.OUTRO_USO]
    # um montante em cima dela: a chapa é de emenda, e não de topo
    g, _p, _b, c = _com_tampa()
    m = _pilar(g, "M", 0.0, TOPO + 0.0095, 5.0)
    _soldar(g, c.id, m.id, perna=6.0)
    assert ap.OUTRA_CHAPA in [m.motivo for m in _paineis(g)[0].mesas]


def test_enrijecedores_junto_da_tampa_levam_a_forca():
    g, p, b, c = _com_tampa()
    _enrijecer(g, p, 3.5 + BRACO / 2)
    x = _da_tampa(g, b, c, 120.0)
    assert (x.situacao, x.motivo) == (sm.SEM_ESFORCO, sm.COM_ENRIJECEDOR)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 120.0, 0.0])})
    assert sum("Tração do enrijecedor" in [q.titulo for q in x.conferencias] for x in v.todas_as_soldas()) == 2
    assert [m.nivel for m in _paineis(g)[0].mesas] == pytest.approx([3.5 - BRACO / 2])


def test_tampa_longe_da_mesa_so_fecha_o_pilar():
    """A 100 mm da mesa a chapa não é enrijecedor, e a solda dela não leva a força do nó."""
    g, _p, b, c = _com_tampa(topo=3.755)
    x = _da_tampa(g, b, c, 120.0)
    assert (x.situacao, x.motivo) == (sm.SEM_ESFORCO, sm.SO_FECHA)
    assert [m.nivel for m in _paineis(g)[0].mesas] == pytest.approx([3.5 - BRACO / 2, 3.5 + BRACO / 2])
    # com uma viga pousada nela, sem solda no modelo, não se sabe: a solda continua com a força toda da ponta
    _viga(g, "VC", (-1.0, 0.0, 3.755 + 0.0095 + 0.155), (1.0, 0.0, 3.755 + 0.0095 + 0.155), 5.0)
    assert _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 120.0, 0.0]), g.e.barras_metalicas[0].id: ([0.0, 0.0, -50.0], [0.0, 90.0, 0.0])}) \
        .uma(g.e.soldas_metalicas[-1], c.id).motivo != sm.SO_FECHA


def test_viga_pousada_na_tampa_grossa_do_pilar_inclinado():
    """A 40° da vertical, com chapa de 50 mm: a face de fora fica a t/2 do meio dela, e não a t/2·cos 40°."""
    a, L, t = math.radians(40), 3.9, 50.0
    e, u = np.array([math.sin(a), 0.0, math.cos(a)]), np.array([math.cos(a), 0.0, -math.sin(a)])
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, L)
    p.fim = tuple(L * e)
    p.angulo = bm.giro_para(p.inicio, p.fim, tuple(u))
    b = _viga(g, "V", tuple((L - 0.35) * e), tuple((L - 0.35) * e + 2 * u), 40.0)
    _soldar(g, p.id, b.id, tipo=ps.TOTAL)
    c = _ret("CT", tuple((L + t / 2000) * e), (0.0, 1.0, 0.0), tuple(u), 0.276, 0.266, t)
    g.e.chapas_metalicas.append(c)
    _soldar(g, p.id, c.id, perna=8.0)

    def so_fecha() -> bool:
        v = _verificador_falso(g, {})
        return v.so_fecha(v.prismas[p.id][0], v.prismas[c.id][0])
    assert so_fecha()
    z = (L + t / 1000 + 0.155) * e
    _viga(g, "VC", tuple(z - u), tuple(z + u), 5.0)
    assert not so_fecha()


def test_viga_por_cima_da_tampa_nao_e_mesa_do_pilar():
    """A viga em cima da chapa: a mesa de baixo dela está a menos de 50 mm, mas não chega à mesa do pilar."""
    g = _limpo()
    p = _pilar(g, "A", 0.0, 0.0, TOPO)
    z = TOPO + 0.0095 + 0.155
    b = _viga(g, "V", (0.0, 0.0, z), (2.0, 0.0, z), 40.0)
    c = _ret("CT", (0.0, 0.0, TOPO + 0.00475), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.276, 0.266, 9.5)
    g.e.chapas_metalicas.append(c)
    _soldar(g, p.id, c.id, perna=6.0)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 120.0, 0.0])})
    q, [t] = v.prismas[p.id][0], v.prismas[c.id]
    assert v.tampa(q, t) and v.mesas_no(q, t) == [] and not v.so_fecha(q, t)


def test_so_a_chapa_da_ponta_de_cima_do_pilar_inteiro_e_tampa():
    g = _limpo()
    baixo, cima = _pilar(g, "A1", 0.0, 0.0, 3.0), _pilar(g, "A2", 0.0, 3.0095, 6.0)
    placas = [_ret(f"C{k}", (0.0, 0.0, z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.276, 0.266, 9.5) for k, z in enumerate((-0.00475, 3.00475, 6.00475))]
    g.e.chapas_metalicas += placas
    for p, c in ((baixo, placas[0]), (baixo, placas[1]), (cima, placas[1]), (cima, placas[2])):
        _soldar(g, p.id, c.id, perna=6.0)
    v = _verificador_falso(g, {})
    [q], [r] = v.prismas[baixo.id], v.prismas[cima.id]
    assert [[v.tampa(x, v.prismas[c.id][0]) for c in placas] for x in (q, r)] == [[False, False, False], [False, False, True]]


def test_tampa_fecha_o_painel_da_alma_fina():
    """A chapa em cima e os enrijecedores embaixo fecham o painel: kv passa de 5,34 a 5 + 5/(a/h)² (5.4.3.1.1)."""
    def rd(tampa: bool) -> float:
        g = _limpo()
        p = _pilar(g, "A", 0.0, 0.0, TOPO, VS)
        b = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 10.0)
        _soldar(g, p.id, b.id, tipo=ps.TOTAL)
        _enrijecer(g, p, 3.5 - BRACO / 2, vao=0.531, y=0.00315 + 0.045, b=0.090)
        if tampa:
            c = _ret("CT", (0.0, 0.0, TOPO + 0.00475), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), 0.270, 0.570, 9.5)
            g.e.chapas_metalicas.append(c)
            _soldar(g, p.id, c.id, perna=6.0)
        return _paineis(g)[0].conferencias[0].rd
    vpl, esbeltez = 0.6 * 345 * 550 * 6.3 / 1.1 / 1000, 531 / 6.3        # 84,3
    lp_ = 1.10 * math.sqrt(5.34 * 200e3 / 345)
    assert rd(False) == pytest.approx(vpl * 1.24 * (lp_ / esbeltez) ** 2, rel=2e-3)
    lp_ = 1.10 * math.sqrt((5 + 5 / (BRACO * 1000 / 531) ** 2) * 200e3 / 345)            # 118: escoa inteira
    assert lp_ > esbeltez and rd(True) == pytest.approx(vpl, rel=1e-3)


# --- a mísula -----------------------------------------------------------------------------------------------------------
FUNDO = 0.350                                                             # m, do eixo da viga ao meio da mesa da mísula, na face do pilar
LONGE = 0.700                                                             # m, o comprimento dela


def _misula(g, pilar, b, lado: int = -1, x: float = FACE, no=None, mesa=True, y=0.0, solda_da_mesa=True):
    """A mísula de alma 8 e mesa 165 × 9,5 mm, soldada na viga e no pilar (ou em `no`), com a mesa cortada no esquadro dela."""
    alto, na_viga = FUNDO - 0.155, 0.155
    alma = ps.ChapaMetalica(f"MA{lado}", origem=(x, y, 3.5 + lado * na_viga), u=(1.0, 0.0, 0.0), v=(0.0, 0.0, 1.0), espessura=8.0, posicao=ps.CENTRADA,
                            contorno=[(0.0, 0.0), (0.0, lado * (alto - 0.005)), (LONGE, 0.0)][::-lado])
    g.e.chapas_metalicas.append(alma)
    no = no or pilar.id
    _soldar(g, b.id, alma.id, perna=5.0)
    _soldar(g, no, alma.id, perna=5.0)
    if mesa:
        L = math.hypot(LONGE, alto)
        u = (LONGE / L, 0.0, -lado * alto / L)
        c = ps.ChapaMetalica(f"MM{lado}", origem=(x, y, 3.5 + lado * FUNDO), u=u, v=(0.0, 1.0, 0.0), espessura=9.5, posicao=ps.CENTRADA,
                             contorno=[(0.0, -0.0825), (L, -0.0825), (L, 0.0825), (0.0, 0.0825)])
        g.e.chapas_metalicas.append(c)
        _soldar(g, alma.id, c.id, perna=5.0)
        if solda_da_mesa:
            _soldar(g, no, c.id, tipo=ps.TOTAL)
    return g


def _secao(lados=(-1,)):
    """(área, centro, inércia) da viga com a mísula na face do pilar, m, à mão: retângulos a partir do eixo da viga."""
    partes = [(0.165 * 0.0097, s * 0.15015, 0.165 * 0.0097 ** 3 / 12) for s in (1, -1)] + [(0.0058 * 0.2906, 0.0, 0.0058 * 0.2906 ** 3 / 12)]
    for s in lados:
        alma = FUNDO - 0.155 - 0.00475
        partes += [(0.165 * 0.0095, s * FUNDO, 0.165 * 0.0095 ** 3 / 12), (0.008 * alma, s * (0.155 + alma / 2), 0.008 * alma ** 3 / 12)]
    A = sum(a for a, _y, _i in partes)
    cg = sum(a * y for a, y, _i in partes) / A
    return A, cg, sum(i + a * (y - cg) ** 2 for a, y, i in partes)


def test_misula_no_balanco():
    """O binário vai para as mesas de fora, a 350 + 150,15 mm uma da outra; a mesa do meio leva σ·A da seção com a mísula."""
    g, b, pilar = _no(40.0)
    M = _q(g, b) * (2.0 - FACE) ** 2 / 2
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    sem = _paineis(g)[0]
    assert [m.conferencia.sd for m in sem.mesas] == pytest.approx([M / BRACO] * 2, rel=0.01)
    _misula(g, pilar, b)
    [x] = _paineis(g)
    d = FUNDO + BRACO / 2
    _A, cg, inercia = _secao()
    meio = M * abs(-BRACO / 2 - cg) * 0.165 * 0.0097 / inercia
    assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - FUNDO, 3.5 - BRACO / 2, 3.5 + BRACO / 2], abs=2e-3)
    assert [m.da_misula for m in x.mesas] == [True, False, False]
    assert [m.conferencia.sd for m in x.mesas] == pytest.approx([M / d, meio, M / d], rel=0.01)
    # a mesa da mísula empurra o pilar: 1,10·(5·22,7 + 9,5)·345·10,5/1,1
    baixo, _meio, cima = x.mesas
    assert (baixo.conferencia.item, baixo.conferencia.rd) == ("5.7.3", pytest.approx((5 * (10.7 + 1000 * R_HP) + 9.5) * 345 * 10.5 / 1000, rel=1e-3))
    assert (cima.conferencia.item, cima.conferencia.rd) == ("5.7.2", pytest.approx(FLEXAO)) and cima.conferencia.sd < sem.mesas[1].conferencia.sd
    # o painel não conta com ela (D-3417)
    assert x.conferencias[0].sd == pytest.approx(sem.conferencias[0].sd) and x.vigas == (b.id,)
    assert "(mísula)" in ra._quadro_das_mesas(g.e, [x])


def test_a_mesa_da_misula_puxada():
    g, b, pilar = _no(-60.0)                                              # sucção: a mísula puxa a mesa do pilar
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    _misula(g, pilar, b)
    baixo = _paineis(g)[0].mesas[0]
    assert baixo.da_misula and (baixo.conferencia.item, baixo.conferencia.rd) == ("5.7.2", pytest.approx(FLEXAO))


def test_a_normal_e_o_momento_na_secao_com_misula():
    """N = 100 kN no eixo da viga e M = 90: a excentricidade dela até o meio das mesas de fora e até o centro da seção entra no momento."""
    g, b, pilar = _no()
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    for lados in ((-1,), (1,), (-1, 1)):
        g.e.chapas_metalicas.clear()
        g.e.soldas_metalicas = g.e.soldas_metalicas[:1]
        for lado in lados:
            _misula(g, pilar, b, lado)
        v = _verificador_falso(g, {})
        [q] = v.prismas[pilar.id]
        mesas = {(m.qual, m.da_misula): m for m in v.mesas(q, [no for no in v.de if no[0] == b.id])}
        F, M, o = np.array([[100.0, 0.0, 0.0]]), np.array([[0.0, 90.0, 0.0]]), np.array([FACE, 0.0, 3.5])
        forca = {k: float((m.parte_n * F[:, 0] + m.do_momento(F, M, o))[0]) for k, m in mesas.items()}
        A, cg, inercia = _secao(lados)
        ys = {(s, False): s * BRACO / 2 for s in (1, -1)} | {(s, True): s * FUNDO for s in lados}
        alto, baixo = max(ys.values()), min(ys.values())
        assert set(forca) == set(ys)
        for k, y in ys.items():
            if y in (alto, baixo):                                        # N/2 ± (M − N·e)/d, com e a altura do meio
                esperado = 50 + (1 if y == alto else -1) * (90 - 100 * (alto + baixo) / 2) / (alto - baixo)
            else:                                                         # σ = N/A + (M − N·cg)·(y − cg)/I
                esperado = 0.165 * 0.0097 * (100 / A + (90 - 100 * cg) * (y - cg) / inercia)
            assert forca[k] == pytest.approx(esperado, rel=2e-3), (lados, k)
        assert forca[1, 1 in lados] + forca[-1, -1 in lados] == pytest.approx(100.0)


def test_enrijecedor_na_mesa_da_misula():
    """Antes a solda dele saía «Sem esforço»."""
    g, b, pilar = _no()
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    _misula(g, pilar, b)
    _enrijecer(g, pilar, 3.5 - FUNDO)
    v = _verificador_falso(g, {b.id: ([0.0, 0.0, -50.0], [0.0, 250.0, 0.0])})
    feitas = [x for x in v.todas_as_soldas() if x.pecas[1] in [c.id for c in g.e.chapas_metalicas[-2:]]]
    assert len(feitas) == 2
    for x in feitas:
        assert _conta(x, "Compressão do enrijecedor com a faixa da alma").sd == pytest.approx(250 / (FUNDO + BRACO / 2), rel=2e-3)
    assert [m.nivel for m in _paineis(g)[0].mesas] == pytest.approx([3.5 - BRACO / 2, 3.5 + BRACO / 2])


def test_misula_presa_na_chapa_de_ligacao():
    g, b, pilar = _no(40.0)
    b.inicio = (FACE + 0.0125, 0.0, 3.5)
    c = _ret("CH", (FACE, 0.0, 3.4), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 0.20, 0.60, 12.5, ps.FRENTE)
    g.e.chapas_metalicas.append(c)
    _soldar(g, b.id, c.id, perna=6.0)
    g.e.parafusos_metalicos.append(ps.ParafusosMetalicos(lugares=[(FACE, y, 3.4 + z) for y in (-0.06, 0.06) for z in (-0.2, 0.2)], direcao=(-1.0, 0.0, 0.0)))
    _misula(g, pilar, b, x=FACE + 0.0125, no=c.id)
    [x] = _paineis(g)
    assert [(m.da_misula, m.motivo) for m in x.mesas] == [(True, ""), (False, ""), (False, "")]
    # aparafusada, a mesa puxada tem só o limite da alma (D-3923)
    assert x.mesas[2].conferencia.item == "5.7.3"


@pytest.mark.parametrize("mais", [{"mesa": False}, {"solda_da_mesa": False}])
def test_misula_incompleta_fica_sem_conta(mais):
    g, b, pilar = _no(40.0)
    _misula(g, pilar, b, **mais)
    assert [m.motivo for m in _paineis(g)[0].mesas] == [ap.MISULA, ""]


def test_misula_incompleta_com_enrijecedor_na_mesa_da_viga_avisa():
    g, b, pilar = _no(40.0)
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    _misula(g, pilar, b, mesa=False)
    _enrijecer(g, pilar, 3.5 - BRACO / 2)
    assert [m.motivo for m in _paineis(g)[0].mesas] == [ap.MISULA, ""]


@pytest.mark.parametrize(("folga", "motivo"), [(0.040, ""), (0.0, ap.MISULA)])
def test_chapa_da_viga_que_nao_encosta_no_pilar_nao_leva_forca(folga, motivo):
    """Um suporte pendurado na viga perto do pilar não é mísula; encostado nele, não se sabe."""
    g, b, pilar = _no(40.0)
    _soldar(g, pilar.id, b.id, tipo=ps.TOTAL)
    c = _ret("SU", (FACE + folga + 0.10, 0.0, 3.5 - 0.155 - 0.075), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.20, 0.15, 8.0)
    g.e.chapas_metalicas.append(c)
    _soldar(g, b.id, c.id, perna=5.0)
    assert [m.motivo for m in _paineis(g)[0].mesas] == [motivo, ""]


def test_misula_fora_da_alma_do_pilar():
    g, b, pilar = _no(40.0)
    _misula(g, pilar, b, y=0.015)
    assert [m.motivo for m in _paineis(g)[0].mesas] == [ap.FORA_DA_ALMA, "", ""]


def test_misula_no_lance_de_baixo_do_pilar_emendado():
    """A viga chega ao lance de cima e a mesa da mísula ao de baixo: a força dela não some."""
    g = _limpo()
    _pilar(g, "A1", 0.0, 0.0, 3.3)
    p = _pilar(g, "A2", 0.0, 3.3, 7.0)
    b = _viga(g, "V", (0.0, 0.0, 3.5), (2.0, 0.0, 3.5), 40.0)
    _misula(g, g.e.barras_metalicas[0], b)
    _soldar(g, p.id, g.e.chapas_metalicas[0].id, perna=5.0)
    [x] = _paineis(g)
    assert [m.nivel for m in x.mesas] == pytest.approx([3.5 - FUNDO, 3.5 - BRACO / 2, 3.5 + BRACO / 2], abs=2e-3) and x.mesas[0].da_misula


def test_macro_de_joelho_soldada_com_misula():
    """O nó do galpão como a macro o lança: a chapa de topo com a mesa de cima, os enrijecedores com a da mísula, e nada fica sem conta."""
    from test_joelho_e_cumeeira_as4h import W, fazer, lgm, portico
    g = portico(W, W)
    g.V1.carga_permanente = g.V2.carga_permanente = 2.0
    fazer(g, lgm.JOELHO, g.C1, g.V1, uniao=lgm.SOLDADA, misula=lgm.MISULA_EMBAIXO, misula_h=300.0, misula_tw=6.3)
    [x] = [x for x in _paineis(g) if x.pilar == g.C1.id]
    assert [(m.da_misula, m.motivo) for m in x.mesas] == [(False, "")]    # só a mesa do meio, que nada enrijece
    nomes = {c.id: c.nome for c in g.e.chapas_metalicas}
    feitas = {nomes[i]: q for q in _no_portico(g).todas_as_soldas() for i in q.pecas if i in nomes and g.C1.id in q.pecas}
    assert "Tração do enrijecedor" in [c.titulo for c in feitas["JO1.TP1"].conferencias]
    for nome in ("JO1.EN1", "JO1.EN2"):
        assert "Compressão do enrijecedor com a faixa da alma" in [c.titulo for c in feitas[nome].conferencias]
    # a mesa da mísula de aço igual à da viga desce 300 mm da face dela
    v = _no_portico(g)
    [q] = v.prismas[g.C1.id]
    [m] = [m for m in v.chegam(q) if m.da_misula]
    assert abs(1 / m.parte_m) == pytest.approx(0.310 + 0.300 - 0.0097, rel=0.01) and m.soldada
    assert mp.misulas(v, q, v.mesas(q, [m.no], com_misula=False))[0].tw == pytest.approx(0.0063, abs=1e-4)
