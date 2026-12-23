"""VI.11e3l (D-2613, D-2614): os estribos da nervura param na região maciça, e o cortante é o da barra da grelha, como as faixas de
cisalhamento do TQS (FOR0003.FAT do modelo-padrão de geometria especial, com dois capitéis de 1,80 m numa laje lisa nervurada)."""
from __future__ import annotations

import pytest

from estructo.lajes import nervurada as nv
from estructo.lajes import processamento as pl
from tests.test_laje_nervurada_borda_cortante_d2612 import PAINEL, RETANGULAR, _nervura
from tools.obra_padrao_geo_tqs import projeto_geometria


def test_regiao_vale_como_apoio():
    """Faces em 0 e 6, região de 2 a 3, VRd1 = 15, d = 0,27. À esquerda V sobe por 15 em 1,2 + 0,6·5/10 = 1,5 e chega a 20 na face (a
    estação mais perto): de 2 para trás. À direita, 30 na face e 15 em 3,2 + 1·15/20 = 3,95. O valor da região (99) não entra."""
    perfil = [(0.0, 5.0), (1.2, 10.0), (1.8, 20.0), (3.2, 30.0), (4.2, 10.0), (6.0, 5.0)]
    livres = nv.trechos_livres(perfil, [(2.0, 3.0)], 0.0, 6.0)
    assert [(a, b) for a, b, _p in livres] == [(0.0, 2.0), (3.0, 6.0)]
    assert livres[0][2][-1] == (2.0, 20.0) and livres[1][2][0] == (3.0, 30.0)
    (e,), (d,) = (nv.trechos_com_estribo(p, 15.0, a, b, 0.27) for a, b, p in livres)
    assert e == ("b", 2.0, pytest.approx(1.5), 20.0) and d == ("a", 3.0, pytest.approx(3.95), 30.0)


def test_regioes_que_se_tocam_ou_encostam_no_apoio():
    p = [(0.1, 1.0), (2.5, 2.0), (4.0, 3.0), (5.9, 4.0)]
    assert [q[:2] for q in nv.trechos_livres(p, [(3.0, 3.6), (0.0, 1.0), (3.5, 5.0)], 0.0, 6.0)] == [(1.0, 3.0), (5.0, 6.0)]
    assert nv.trechos_livres(p, [(0.0, 6.0)], 0.0, 6.0) == []


def test_ate_a_cubeta_so_perto():
    """Capitel de 2 a 3 m; cubetas de 1,2 a 1,9 e de 3,5 a 4,1: a da esquerda está a 0,10 m (< d = 0,27), a da direita a 0,50 m. A de 1,95
    fica fora da largura da nervura. Em y, os mesmos números com os eixos trocados."""
    v = [(1.2, 0.1, 1.9, 0.6), (3.5, 0.1, 4.1, 0.6), (1.3, 0.8, 1.95, 1.3)]
    assert nv.macico_ate_as_cubetas(v, 0.27, "x", 0.0, 0.7, (2.0, 3.0), (0.0, 6.0)) == (1.9, 3.0)
    girados = [(b, a, d, c) for a, b, c, d in v]
    assert nv.macico_ate_as_cubetas(girados, 0.27, "y", 0.0, 0.7, (2.0, 3.0), (0.0, 6.0)) == (1.9, 3.0)
    assert nv.macico_ate_as_cubetas([], 0.27, "x", 0.0, 0.7, (0.2, 3.0), (0.1, 6.0)) == (0.1, 3.0)       # viga a 0,10 m


def test_linha_vizinha_com_estacoes_desencontradas():
    """Metade da vizinha, 30 kN em 1,5 (40 em 1,0, 20 em 2,0), sobre 16 da nervura (interpolado entre 1 e 2): 16 + 15 = 31. Em 2,0:
    20 + 10. Em 3, onde a vizinha já acabou: 24. No ponto pedido 1,25: 14 + 17,5."""
    s = dict(nv.somar_perfis([(1.0, [(1.0, 12.0), (2.0, 20.0), (3.0, 24.0)]), (0.5, [(1.0, 40.0), (1.5, 30.0), (2.0, 20.0)])], [1.25]))
    assert s == {1.0: 32.0, 1.25: pytest.approx(31.5), 1.5: pytest.approx(31.0), 2.0: 30.0, 3.0: 24.0}


@pytest.fixture(scope="module")
def lisa():
    """O Piso 1. O negativo das bordas não cabe nas nervuras com os critérios padrão; aqui só interessa o cortante."""
    original = nv.tl.negativo

    def negativo(painel, lado, d, m, *a, **k):
        return original(painel, lado, d, min(m, 1.0), *a, **k)
    barras, perfil = {}, nv.perfil_cortante

    def perfil_cortante(proc, painel, d):
        barras[d] = perfil(proc, painel, d)
        return barras[d]
    ed = (proj := projeto_geometria()).edificios[0]
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(nv.tl, "negativo", negativo)
        mp.setattr(nv, "perfil_cortante", perfil_cortante)
        (lp,) = pl.processar_pavimento(proj, ed, ed.pavimentos[1].id).lajes.values()
    assert lp.erro is None
    return lp.nervurada, ed.pavimentos[1].lajes[0].nervura, barras


def test_nenhum_estribo_dentro_do_capitel(lisa):
    nd, nervura, _barras = lisa
    vistos = 0
    for d in "xy":
        for n in nd.nervuras[d]:
            for u0, u1 in nv.trechos_macicos(nv.faixas_macicas(nervura, d), d, n.coord):
                vistos += 1
                assert all(max(e.inicio, e.fim) <= u0 + 1e-9 or min(e.inicio, e.fim) >= u1 - 1e-9 for e in n.estribos), (d, n.coord)
        for f in nd.faixas_estribos:
            for c in f.coords:
                for u0, u1 in nv.trechos_macicos(nv.faixas_macicas(nervura, d), d, c) if f.direcao == d else ():
                    a, b = sorted((f.estribo.inicio, f.estribo.fim))
                    assert b <= u0 + 1e-9 or a >= u1 - 1e-9
    assert vistos == 10


# FOR0003.FAT do TQS: (direção, linha, de, até, VSd) junto dos capitéis (5,10 a 6,90 em y; também 11,10 a 12,90 em x) e das vigas, m e kN
# Na y 6,867 o Estructo começa 16 cm depois na ponta de longe: com 3 barras maiores o VRd1 dela é 25,3 kN, e o V, de 23,7 a 26,2, só passa ali
FAT = [("x", 5.695, 4.429, 5.038, 29.1), ("x", 6.305, 4.429, 5.038, 30.0), ("y", 5.648, 4.476, 5.086, 25.8),
       ("y", 6.867, 4.476, 5.086, 26.3), ("y", 11.743, 4.476, 5.086, 30.6), ("y", 12.352, 4.476, 5.086, 29.2),
       ("y", 12.352, 6.914, 7.524, 26.2), ("x", 5.695, 0.0, 0.159, 25.6), ("x", 6.305, 0.0, 0.159, 25.5),
       ("x", 5.695, 17.841, 18.0, 25.2), ("x", 6.305, 17.841, 18.0, 25.2), ("y", 12.352, 11.818, 12.0, 32.3)]


@pytest.mark.parametrize("d,linha,de,ate,vsd", FAT)
def test_como_o_fat_do_tqs(lisa, d, linha, de, ate, vsd):
    """O TQS vai de nó a nó da malha; o Estructo interpola e para na face da cubeta, até 7 cm antes do nó. O V da barra fica a até 1,5 %.
    O VSd dos estribos nunca é menor; é maior onde a nervura leva metade da linha do pilar que passa pelas cubetas (D-503), que o TQS não
    soma."""
    n = next(n for n in lisa[0].nervuras[d] if abs(n.coord - linha) < 0.01)
    e = next(e for e in n.estribos if min(e.inicio, e.fim) < ate and max(e.inicio, e.fim) > de)
    a, b = sorted((e.inicio, e.fim))
    # junto do apoio o TQS conta do eixo da viga; o Estructo, da face (7,5 cm)
    assert a <= max(de, 0.075) + (0.17 if (d, linha) == ("y", 6.867) else 0.07) and b >= min(ate, 17.925 if d == "x" else 11.925) - 0.07
    # sem os nós das pontas, onde também chega a barra vizinha
    barra = next(p for t, p in lisa[2][d].items() if abs(t - linha) < 0.01)
    assert max(v for u, v in barra if de + 5e-3 < u < ate - 5e-3) == pytest.approx(vsd, rel=0.015)
    assert e.vsd >= vsd * 0.985 and e.ok


def test_borda_com_fileira_retirada_desconta_a_cubeta():
    """D-2612, item aberto. Cubetas de 0,48 m (em y) a cada 0,60 m, viga até 0,075. Sem fileiras retiradas (centro em 0,70): 0,385 m
    maciços, e a largura tributária de 0,60 não limita. Com uma fileira a menos (centro em 1,30), a nervura em 1,00: maciço de
    0,075 a 1,06 = 0,985 m; dos 0,60 m dela, 0,30 − 0,06 = 0,24 caem na cubeta: sobram 0,36. A linha em 0,50, longe da cubeta: 0,60."""
    perto, longe = (_nervura(RETANGULAR, 0, 0.9, 0.6, 0.8, y0) for y0 in (0.70, 1.30))
    larg = nv.largura_macica_na_borda
    assert larg(perto, PAINEL, "x", 0.40, largura=0.60, intereixo=0.60) == pytest.approx(0.385)
    assert larg(longe, PAINEL, "x", 1.00) == pytest.approx(0.985)
    assert larg(longe, PAINEL, "x", 1.00, largura=0.60, intereixo=0.60) == pytest.approx(0.36)
    assert larg(longe, PAINEL, "x", 0.50, largura=0.60, intereixo=0.60) == pytest.approx(0.60)


@pytest.mark.parametrize("d,linha,u", [("x", 5.086, 7.02), ("x", 6.914, 7.02), ("y", 12.352, 11.59)])
def test_parcela_da_linha_do_pilar_nao_se_perde(lisa, d, linha, u):
    """Achado da revisão: V próprio 16,2 + metade de 31,8 da linha vizinha = 32,1 kN > VRd1 = 23,1 em (7,02; 5,086), sem estribo."""
    n = next(n for n in lisa[0].nervuras[d] if abs(n.coord - linha) < 0.01)
    assert any(min(e.inicio, e.fim) <= u <= max(e.inicio, e.fim) for e in n.estribos)
