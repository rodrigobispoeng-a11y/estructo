"""MET.29k: dois U laminados pelas costas, com a chapa de nó entre eles: o perfil, a verificação pela NBR 8800 e o nó de treliça (D-3269).

As contas à mão usam o catálogo: U 6" × 12,20 (h 152,4, b 48,8, tw 5,08, tf 8,71 mm) e as propriedades de um U, por Steiner. O 3D se confere contra a geometria da
análise em `conferir`, da MET.29j.
"""
from __future__ import annotations

import math

import numpy as np
import pytest
from shapely.geometry import Polygon
from test_ligacoes_do_projeto_met29 import galpao, importar
from test_no_de_trelica_duas_pecas_met29j import ALMA_OU_ABA, BANZO, DUPLA, L2, U6, conferir, em_banzo, em_no, leitura, solto, tesoura
from test_no_de_trelica_no_3d_met29h import aprovada, nos, trocar

from estructo.aco import barras as ba
from estructo.aco import monossimetricas as mono
from estructo.aco import secoes as sc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import barras_de_aco as bda
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import perfis_metalicos as pf
from tests.test_verificacao_metalica_met21 import _peca

A36 = aco("ASTM A36")
U3, U8 = 'U 3" × 6,10', 'U 8" × 17,10'
DUPLO, BANZO_U, BANZO_U8 = f"2{U3} (8 mm)", f"2{U6} (8 mm)", f"2{U8} (8 mm)"
ALMA_OU_ABA |= {DUPLO: 2 * 4.32, BANZO_U: 2 * 5.08, BANZO_U8: 2 * 5.59}


# --- o perfil -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("nome", [p.nome for p in pf.catalogo().values() if p.forma == "2UC"][::5])
def test_sao_dois_corpos_com_a_folga_entre_as_almas(nome):
    p = pf.perfil(nome)
    um, (a, b) = pf.componente(p), pf.contornos(p)
    assert um.forma == "U" and p.massa == pytest.approx(2 * um.massa) and p.b == pytest.approx(2 * um.b + p.folga)
    um_so = Polygon(pf.contorno(um)).area
    for c, lado in ((a, -1), (b, 1)):
        q = Polygon(c.contorno)
        assert q.is_valid and q.exterior.is_ccw and q.area == pytest.approx(um_so)
        x0, _y0, x1, _y1 = q.bounds
        # a alma encosta na folga e as mesas abrem para fora
        assert sorted((abs(x0), abs(x1))) == pytest.approx([p.folga / 2000, p.b / 2000]) and lado * q.centroid.x < p.b / 4000 + p.folga / 4000
        # as geratrizes ficam nas quinas da alma, de costas
        assert {round(1000 * c.contorno[k][0], 3) for k in c.geratrizes} >= {round(lado * p.folga / 2, 3)}


def test_so_como_barra():
    g = tesoura()
    with pytest.raises(cm.ComandoRecusado, match="os dois U pelas costas só se lançam como barra"):
        bda.trocar_perfis(g.e, [{"id": next(p for p in g.e.pavimentos if p.vigas).vigas[0].id, "perfil": DUPLO}])


# --- a seção e a verificação --------------------------------------------------------------------------------------------
def test_secao_por_steiner():
    """Ix = 2·Ix1; Iy = 2·(Iy1 + A1·(xg + 4 mm)²); Zy = 2·A1·(xg + 4 mm), porque cada U fica inteiro de um lado do eixo."""
    s, um = sc.secao(BANZO_U), sc.secao(U6)
    d = um.xg + 0.004
    assert (s.area, s.ix, s.iy, s.zy) == pytest.approx((2 * um.area, 2 * um.ix, 2 * (um.iy + um.area * d ** 2), 2 * um.area * d))
    assert (s.x0, s.y0, s.xg) == (0.0, 0.0, pytest.approx(s.b / 2)) and s.rmin_componente == pytest.approx(um.ry)


def test_compressao_a_mao():
    """5.3.6: 3 m, com duas ligações intermediárias (ℓ = 1 m). ℓ/rmín do U 6" fica acima de 40: Ne,m = Ne·λ²/(λ² + (0,75·ℓ/rmín)²)."""
    s, um = sc.secao(BANZO_U), sc.secao(U6)
    r = mono.compressao_composta(s, A36, 3.0, 3.0, 1.0, quantidade=2)
    ry, entre = math.sqrt(um.iy / um.area + (um.xg + 0.004) ** 2), 1.0 / math.sqrt(um.iy / um.area)
    assert 40 < entre < 0.75 * 3.0 / ry
    ne = math.pi ** 2 * 200e3 * s.area * (ry / 3.0) ** 2 / (1 + (0.75 * entre * ry / 3.0) ** 2)
    lam = math.sqrt(s.area * 250 / ne)
    chi = 0.658 ** lam ** 2 if lam <= 1.5 else 0.877 / lam ** 2
    assert dict(r.modos)["Flexão em y"] == pytest.approx(chi * s.area * 250 / 1.10 * 1e3)            # as chapas do U 6" não flambam localmente
    assert r.modo == "Flexão em y" and {n for n, _v in r.modos} == {"Flexão em x", "Flexão em y", "Torção"}
    # torção com J e Cw dos dois soltos: Ne = (π²·E·Cw/L² + G·J)/r0²
    nez = (math.pi ** 2 * 200e3 * 2 * um.cw / 9.0 + 77e3 * 2 * um.j) / (um.ix / um.area + ry ** 2)
    chi = 0.658 ** (s.area * 250 / nez)
    assert dict(r.modos)["Torção"] == pytest.approx(chi * s.area * 250 / 1.10 * 1e3, rel=1e-6)


def test_flexao_e_cortante_sao_o_dobro_de_um():
    s, um = sc.secao(BANZO_U), sc.secao(U6)
    for f in (lambda q: ba.flexao_x(q, A36, 2.0), lambda q: ba.flexao_y(q, A36), lambda q: ba.cortante_y(q, A36), lambda q: ba.cortante_x(q, A36)):
        assert f(s).rd == pytest.approx(2 * f(um).rd) and f(s).modo == f(um).modo


def _axial(n: float, L: float = 3.0):
    esf = np.zeros((1, 3, 6))
    esf[0, :, 0] = -n
    return ve._verificar_peca(_peca(BANZO_U, L), A36, ["C1"], np.linspace(0, L, 3), esf)  # noqa: SLF001


def test_no_edificio_conta_as_chapas_entre_os_dois():
    pior, avisos = _axial(50.0)
    s = sc.secao(BANZO_U)
    n = mono.ligacoes_minimas(s, 3.0, 3.0, 3.0, True)
    assert pior["Compressão"].resistente == pytest.approx(mono.compressao_composta(s, A36, 3.0, 3.0, 3.0 / (n + 1), quantidade=n).rd)
    assert avisos == [f"Conta com {n} chapas entre os dois U ao longo da barra, soldadas ou com parafusos protendidos."]
    pior, _avisos = _axial(-50.0)
    assert pior["Tração"].resistente == pytest.approx(2 * sc.secao(U6).area * 250e3 / 1.10)


# --- o nó de treliça ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("sobe", (0.0, 0.35))
@pytest.mark.parametrize("banzo, perfis", ((BANZO_U, (DUPLO, DUPLO)), (BANZO_U, (DUPLA, L2)), (BANZO_U8, (DUPLO, BANZO_U)), (f"2{'L 3" × 1/4"'} (8 mm)", (DUPLO, U6))))
def test_no_com_dois_u(banzo, perfis, sobe):
    """Uma fila na alma até 150 mm de altura e duas dali em diante, nas barras e no banzo, como a conta."""
    g = solto(2.0, perfis, sobe, banzo)
    aprovada(g, lj.nova(leitura(g), em_no(g)))
    r = importar(g)
    assert not r.fora and r.lugares == 1
    m = conferir(g, g.e.ligacoes_projeto[0])
    if banzo == BANZO_U8:
        assert len({round(q[2], 4) for q in next(x for x in g.e.parafusos_metalicos if x.id == m.criadas["PB"]).lugares}) >= 2


def test_tesoura_toda_de_dois_u():
    """Os montantes nascem com as costas no plano da tesoura, e todo nó em que o banzo passa inteiro, e a cumeeira, vai ao 3D."""
    g = tesoura(banzo_superior=BANZO_U, banzo_inferior=BANZO_U, montante=DUPLO, diagonal=DUPLO)
    meus = em_banzo(g)
    assert len(meus) == 14 and all(x.calculavel and x.entre_as_duas == 8.0 for x in meus), [x.motivo for x in meus]
    lida = leitura(g)
    for x in meus:
        aprovada(g, lj.nova(lida, [x], nomes=[q.nome for q in g.e.ligacoes_projeto]))
    assert not importar(g).fora
    for y in g.e.ligacoes_projeto:
        assert il.situacao(g.e, y).nome == il.NO_3D
        conferir(g, y)


def test_linha_dos_furos_do_banzo_mudada():
    g = solto(2.0, (DUPLO, DUPLO), 0.0, BANZO_U)
    aprovada(g, trocar(lj.nova(leitura(g), em_no(g)), gabarito_banzo=0.0, n_banzo=4))
    assert not importar(g).fora
    m = conferir(g, g.e.ligacoes_projeto[0])
    assert m.parametros["gabarito_banzo"] == 0.0 and len(next(x for x in g.e.parafusos_metalicos if x.id == m.criadas["PB"]).lugares) == 4


@pytest.mark.parametrize("banzo", (BANZO_U, BANZO_U8, BANZO))
def test_barras_dos_dois_lados_do_banzo_duplo(banzo):
    """As duas chapas ficariam no mesmo lugar, com os mesmos parafusos no banzo: nem a lista nem a macro aceitam."""
    g = solto(2.0, (DUPLO, DUPLO), 0.0, banzo)
    no = np.array([22.0, 0.0, 6.0])
    for k, x in ((3, 1.2), (4, -1.2)):
        g.e.barras_metalicas.append(bm.BarraMetalica(f"D{k}", inicio=tuple(no), fim=tuple(no + (x, 0.0, -1.2)), perfil=DUPLO))
    assert not nos(g) and any("dos dois lados do banzo" in x.motivo for x in lp.lugares(g.e))
    with pytest.raises(lgm.LigacaoInvalida, match="dos dois lados de BI"):
        gl.gerar(g.e, lgm.LigacaoMetalica("CN1", lgm.NO, [b.id for b in g.e.barras_metalicas[-5:]], {**lgm.padroes(lgm.NO), "espessura": 8.0}))


@pytest.mark.parametrize("giro", (0.0, 30.0, 60.0))
def test_contraventamento_no_no_nao_e_barra_do_outro_lado(giro):
    """Tesoura girada em planta, com uma cantoneira horizontal e perpendicular a ela em cada nó: os 14 nós continuam valendo."""
    g, a = galpao(), math.radians(giro)
    c, s = math.cos(a), math.sin(a)
    v = {"banzo_superior": BANZO_U, "banzo_inferior": BANZO_U, "montante": DUPLO, "diagonal": DUPLO}
    g.h.executar(cj.lancar(g.e, cj.ConjuntoMetalico("TS1", cj.TESOURA, [(20.0, 0.0, 6.0), (20.0 + 12 * c, 12 * s, 6.0)], parametros=v)))
    antes = em_banzo(g)
    for k, x in enumerate(antes):
        n = np.array(x.ponto)
        for lado in (-1, 1):
            g.e.barras_metalicas.append(bm.BarraMetalica(f"C{k}{lado}", inicio=tuple(n), fim=tuple(n + 1.5 * lado * np.array([-s, c, 0.0])), perfil=L2))
    assert {x.pecas for x in antes} <= {x.pecas for x in nos(g)} and len(antes) == 14


def test_as_outras_macros_recusam():
    g = solto(2.0, (DUPLO, DUPLO), 0.0, BANZO_U)
    with pytest.raises(lgm.LigacaoInvalida, match="um par de U pelas costas"):
        gl.gerar(g.e, lgm.LigacaoMetalica("EN1", lgm.ENRIJECEDORES, [g.e.barras_metalicas[-1].id], lgm.padroes(lgm.ENRIJECEDORES)))


def test_os_dois_u_saem_tambem_do_perfil_proprio():
    """MET.28h: do U próprio, com a chapa de 8 mm: largura 2 b + 8, e massa e área em dobro."""
    from dataclasses import replace
    u = next(p for p in pf.de_fabrica().values() if p.familia == pf.U_LAMINADO)
    dois = next(p for p in pf.compostos([replace(u, nome="U próprio")]) if p.nome == "2U próprio (8 mm)")
    assert (dois.forma, dois.folga) == ("2UC", 8.0) and pf.nome_do_componente(dois) == "U próprio"
    assert (dois.b, dois.massa, dois.area) == pytest.approx((2 * u.b + 8, 2 * u.massa, 2 * u.area))
