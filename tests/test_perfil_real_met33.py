"""MET.33: o contorno dos perfis com a geometria real, dos raios de laminação e de dobra à mesa inclinada do U."""
import math

import pytest

from estructo.aco import secoes as sc
from estructo.geometria import poligonos as pg
from estructo.modelo import perfis_metalicos as pf

LAMINADOS = [p for p in pf.catalogo().values() if p.familia in (pf.W_HP, pf.U_LAMINADO, pf.CANTONEIRA)]
DE_CHAPA = [p for p in pf.catalogo().values() if p.familia in (pf.U_DOBRADO, pf.UE_DOBRADO)]


def _area(p) -> float:
    return pg.area_assinada(pf.contorno(p)) - (pg.area_assinada(pf.vazio(p)) if pf.vazio(p) else 0.0)


def _inercias(p) -> tuple[float, float, float]:
    """(xg a partir da esquerda, ix, iy) do polígono, em cm e cm⁴."""
    c = [(100 * x, 100 * y) for x, y in pf.contorno(p)]
    a = sx = ixx = iyy = 0.0
    for (x0, y0), (x1, y1) in zip(c, [*c[1:], c[0]]):
        k = x0 * y1 - x1 * y0
        a, sx = a + k / 2, sx + k * (x0 + x1) / 6
        ixx, iyy = ixx + k * (y0 * y0 + y0 * y1 + y1 * y1) / 12, iyy + k * (x0 * x0 + x0 * x1 + x1 * x1) / 12
    return sx / a + p.b / 20, ixx, iyy - sx * sx / a


@pytest.mark.parametrize("p", LAMINADOS, ids=lambda p: p.nome)
def test_a_area_do_desenho_e_a_publicada(p):
    """W e HP: o raio sai da área. U: a regra do padrão americano, sem usar a área. Cantoneira: a área publicada é a dos cantos vivos,
    arredondada em 0,01 cm² nas miúdas."""
    folga = {pf.W_HP: 0.004, pf.U_LAMINADO: 0.015, pf.CANTONEIRA: 0.035}[p.familia]
    assert _area(p) * 1e4 == pytest.approx(p.area, rel=folga)


@pytest.mark.parametrize("p", [p for p in LAMINADOS if p.familia == pf.U_LAMINADO], ids=lambda p: p.nome)
def test_u_laminado_reproduz_o_centro_e_as_inercias_publicadas(p):
    """O centro de gravidade e as inércias da tabela não entram no desenho: conferem a inclinação da mesa e os raios. Com a mesa de espessura
    constante, iy passa até 25 % do publicado."""
    ix, iy, _wy, xg = sc._U_LAMINADO[p.nome[2:]]
    achado = _inercias(p)
    assert achado[0] == pytest.approx(xg, abs=0.045)
    assert achado[1] == pytest.approx(ix, rel=0.03) and achado[2] == pytest.approx(iy, rel=0.05)


@pytest.mark.parametrize("nome, raio", [("W 200 × 15,0", 10), ("HP 310 × 79,0", 16), ("W 610 × 101,0", 16), ("W 410 × 60,0", 12)])
def test_raio_do_w_e_tangente_a_alma_e_a_mesa(nome, raio):
    """Raios das bitolas da Gerdau: 10, 12 e 16 mm. O arco sai da mesa e chega à alma sem quina."""
    p = pf.perfil(nome)
    c = [(1000 * x, 1000 * y) for x, y in pf.contorno(p)]
    na_mesa = max(x for x, y in c if abs(y - (p.h / 2 - p.tf)) < 1e-6 and x < p.b / 2 - 1e-6)
    na_alma = max(y for x, y in c if abs(x - p.tw / 2) < 1e-6)
    r = na_mesa - p.tw / 2
    assert r == pytest.approx(raio, abs=0.35) and p.h / 2 - p.tf - na_alma == pytest.approx(r)
    assert 1000 * pf.distancia_k(p) == pytest.approx(p.tf + r)
    centro = (na_mesa, na_alma)
    arco = [q for q in c if 0 < q[0] <= na_mesa + 1e-6 and q[1] >= na_alma - 1e-6 and q[1] < p.h / 2 - p.tf + 1e-6]
    assert len(arco) == 6 and all(math.dist(q, centro) == pytest.approx(r) for q in arco)


def test_raio_da_cantoneira_e_o_das_tabelas():
    """k − t das tabelas do AISC: 1/4" até 2.1/2", 3/8" até 4", 1/2" até 6" e 5/8" na de 8"; a ponta tem a metade."""
    for nome, r in (('L 2" × 1/4"', 6.35), ('L 3" × 3/8"', 9.525), ('L 4" × 1/2"', 9.525), ('L 6" × 1/2"', 12.7), ('L 8" × 3/4"', 15.875)):
        assert [1000 * v for v in pf.raios(pf.perfil(nome))] == pytest.approx([r, r / 2])


@pytest.mark.parametrize("p", DE_CHAPA, ids=lambda p: p.nome)
def test_dobrados_e_tubos_tem_o_raio_de_dobra_da_conta(p):
    """O contorno e a linha média da conta (`secoes`) são a mesma seção: raio de dentro igual à espessura."""
    assert _area(p) == pytest.approx(sc.secao(p.nome).area, rel=0.006)


def test_tubo_retangular_tem_o_raio_da_conta():
    p = pf.perfil("TR 200 × 100 × 6,30")
    assert _area(p) == pytest.approx(sc.secao(p.nome).area, rel=0.003)


def test_so_as_quinas_e_as_dobras_viram_linha():
    """W: as oito pontas das mesas. U dobrado: as quatro das mesas e duas por dobra. Soldado: todos os vértices. Tubo redondo: nenhuma."""
    quantas = {"W 200 × 15,0": 8, "U 100 × 50 × 3,00": 8, "TR 200 × 100 × 6,30": 8, 'L 2" × 1/4"': 3, 'U 6" × 12,20': 4, "CS 200 × 50": 12,
               "TC 114,30 × 6,30": 0}
    for nome, n in quantas.items():
        assert len(pf.geratrizes(pf.perfil(nome))) == n, nome


def test_soldados_ficam_com_os_cantos_vivos():
    p = next(p for p in pf.catalogo().values() if p.familia == pf.SOLDADO["VS"])
    assert pf.contorno(p) == pf.contorno_vivo(p)


def test_ifc_leva_os_raios(tmp_path):
    import ifcopenshell

    from estructo.bim.exportar_ifc import _perfil_do_catalogo
    f = ifcopenshell.file(schema="IFC4")
    materiais, por = {}, {}
    for nome in ("W 200 × 15,0", 'U 6" × 12,20', "U 100 × 50 × 3,00", "TR 200 × 100 × 6,30"):
        _perfil_do_catalogo(f, nome, materiais, por)
    i, u = f.by_type("IfcIShapeProfileDef")[0], f.by_type("IfcUShapeProfileDef")[0]
    assert i.FilletRadius == pytest.approx(0.010, abs=2e-4)
    assert u.FilletRadius == pytest.approx(0.00762, abs=1e-5) and u.EdgeRadius == pytest.approx(0.00305, abs=1e-5)
    assert math.tan(u.FlangeSlope) == pytest.approx(1 / 6)
    assert len(f.by_type("IfcArbitraryProfileDefWithVoids")) == 1


# --- a ligação metálica: chapas pelo plano médio, com a curva só no desenho -------------------------------------------
def _barra(nome: str, perfil: str):
    from estructo.aco import ligacao_mef as lm
    from estructo.aco import ligacao_tipos as lt
    return lt.Barra(nome, sc.secao(perfil), lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0))


def _ligacao(diagonal: str = ""):
    from estructo.aco import ligacao_tipos as lt
    pilar = _barra("P1", "HP 250 × 62,0")
    p = lt.sugerir(lt.TRELICA, None, pilar, diagonais=[lt.Diagonal(_barra("D1", diagonal), 0.0)]) if diagonal else \
        lt.sugerir(lt.TOPO, _barra("V1", "W 310 × 38,7"), pilar)
    p.casos = {"ELU 1": (1.0,) * (1 if diagonal else 6)}
    return lt.montar(p)


def _area_do_corte(g, barra: str, direita, cima, ponto) -> float:
    """cm² da barra no plano por `ponto`, como sai no detalhe em DXF."""
    from estructo.aplicacoes import ligacao_metalica_desenho as ds
    v = ds.Vista(direita, cima)
    v.corte = float(v.fundo @ ponto)
    ds.projetar(v, [ds.solido(g, p) for p in g.pecas if p.barra == barra])
    return 1e4 * sum(c.area for c in v.cortadas)


@pytest.mark.parametrize("barra, area", [("P1", 79.6), ("V1", 49.7)])
def test_o_corte_da_ligacao_tem_a_area_publicada(barra, area):
    """W e HP: a alma, as mesas e os quatro raios somam a área da tabela; só com as chapas faltariam 1,0 a 1,7 %."""
    from estructo.aplicacoes.ligacao_metalica_desenho import X, Y, Z
    g = _ligacao()
    achado = _area_do_corte(g, "P1", Y, X, 0.3 * Z) if barra == "P1" else _area_do_corte(g, "V1", Y, Z, 0.35 * X)
    assert achado == pytest.approx(area, rel=0.003)


@pytest.mark.parametrize("perfil, folga", [('L 2.1/2" × 1/4"', 0.01), ('U 6" × 12,20', 0.01), ("U 150 × 50 × 3,00", 0.001)])
def test_cantoneira_u_e_dobrado_na_ligacao(perfil, folga):
    """Duas peças: a área é o dobro da do contorno. No laminado sobra a ponta arredondada da aba, que ali fica reta; na dobra não sobra nada."""
    from estructo.aplicacoes.ligacao_metalica_desenho import X, Y, Z
    g = _ligacao(perfil)
    x = next(p for p in g.pecas if p.barra == "D1").poligonos[0][:, 0].mean() + 0.03
    assert _area_do_corte(g, "D1", Y, Z, x * X) == pytest.approx(2e4 * pg.area_assinada(pf.contorno(pf.perfil(perfil))), rel=folga)


def test_o_3d_da_ligacao_ganha_as_curvas_e_segue_a_deformada():
    """A alma leva as quatro curvas: os pontos novos ficam entre a alma e a mesa e andam com os nós da linha do encontro."""
    import numpy as np

    from estructo.aco import ligacao_mef as lm
    from estructo_ui.janelas import vista_ligacao as vl
    g = _ligacao()
    _m, _, malha, peca = lm.malhar(g)
    alma = next(c for c in vl.corpos(g, malha.nos, malha.quads, peca) if c.nome == "P1 alma")
    p, raio = pf.perfil("HP 250 × 62,0"), g.raios["P1"][0]
    y = np.abs(alma.p[:, 1])
    assert y.max() == pytest.approx(p.tw / 2000 + raio) and len(alma.p) == len(alma.no) and alma.faces.max() < len(alma.p)
    u = np.zeros((len(malha.nos), 6))
    u[:, 2] = 0.01
    andou = next(c for c in vl.corpos(g, malha.nos, malha.quads, peca, u, 2.0) if c.nome == "P1 alma").p - alma.p
    assert np.allclose(andou, [0, 0, 0.02])


def test_vista_de_trabalho_nao_risca_os_raios_do_pilar():
    """Só as oito pontas das mesas do W têm linha de pé; pilar de concreto e contorno que não é o do perfil ficam com todas."""
    assert len(pf.linhas_do_lance("W 200 × 15,0", len(pf.contorno(pf.perfil("W 200 × 15,0"))))) == 8
    assert pf.linhas_do_lance("", 4) == range(4) and pf.linhas_do_lance("W 200 × 15,0", 12) == range(12)


def test_o_resto_da_subtracao_na_espessura_nao_faz_outra_chapa():
    """No galpão, com o recuo da viga pelo raio real, a chapa da outra ponta saía com 15,999999999999998 mm e ganhava a marca TP2."""
    from estructo.aco.fabricacao import Parte
    s = 6.4
    inicio, fim = Parte("TP", (0.0, 16.0, -82.5, 82.5, -170.0, 170.0)), Parte("TP", (s, s + 16.0, -82.5, 82.5, -170.0, 170.0))
    assert fim.chapa.t != 16.0
    assert fim.chapa.forma == inicio.chapa.forma
