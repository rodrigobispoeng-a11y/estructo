"""MF.5 e MF.6: concreto armado pelos campos de tensão compatíveis na calculadora de elementos finitos.

Oráculos: contas à mão (tirante e prisma) e as cargas últimas publicadas em Kaufmann, Mata-Falcón et al., *Compatible Stress
Field Design of Structural Concrete* (2020): viga-parede de Schlaich (tabela 5.2, modelo 4: 3 626 kN), viga T (tabela 5.6:
233,0 kN·m com a mesa inteira) e vigas ensaiadas por Leonhardt e Walther (tabela 6.5, modelo M4). O livro usa outro programa, com
aderência e malha próprias: tolerância de 5 % nas duas primeiras e de 7 % nas ensaiadas, em que o aço dos estribos entra
com a resistência do aço de flexão. O dente Gerber é o ensaio 2-DL3 de Hasselt (reação última 524 kN), com a posição das
barras suposta: 15 %.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.mef import csfm as cm
from estructo.mef import exemplos_csfm as ec
from estructo.mef import modelo as mo


def _prisma(fz: float, gama_s=1.15, **k) -> mo.Modelo:
    """Peça de 0,4 × 1,6 × 0,2 m com chapas de aço nas pontas e a carga uniforme na de cima."""
    m = ec._modelo("p", 25.0, 28000.0, {"C": 0.2, "Chapa": 0.2}, mo.ConcretoArmado(1.4, gama_s, 0.85, **k))
    m.nova_area(ec._ret(0, 0, .4, 1.6), "C")
    ec._apoio(m, 0, .4, 0, True, .1)
    x, y = ec._chapa(m, 0, .4, 1.6, .1)
    pts = [m.ponto_em((v, 0, y)) for v in (0, x, .4)]
    m.cargas_linha = [mo.CargaLinha(ec.CASO, a, b, (0, 0, fz / .4), (0, 0, fz / .4)) for a, b in zip(pts, pts[1:])]
    m.vinculos_linha = [mo.VinculoLinha(m.ponto_em((0, 0, -.1)), m.ponto_em((.4, 0, -.1)), ec.SO_Z)]
    m.malha.tamanho = 0.1
    return m


def test_tirante():
    """Peça sem chapas puxada nas pontas das barras, 4 Ø 16: na fissura só há o aço, e a carga última é As·ftk/γs =
    804,2 mm² · 540/1,15 = 377,6 kN."""
    m = _prisma(100.0)
    m.areas = [a for a in m.areas if m.material(m.espessura(a.espessura).material).fck]
    m.vinculos_linha = [mo.VinculoLinha(m.ponto_em((0, 0, 0)), m.ponto_em((.4, 0, 0)), ec.SO_Z)]
    m.cargas_linha = []
    m.nova_armadura((.1, 0, 0), (.1, 0, 1.6), 16.0, 2)
    m.nova_armadura((.3, 0, 0), (.3, 0, 1.6), 16.0, 2)
    m.ponto(m.ponto_em((0, 0, 0))).vinculo = ec.XZ
    m.areas[0].pontos = [m.ponto_em(p) for p in ((0, 0, 0), (.4, 0, 0), (.4, 0, 1.6), (.3, 0, 1.6), (.1, 0, 1.6), (0, 0, 1.6))]
    m.cargas_ponto = [mo.CargaPonto(ec.CASO, m.ponto_em((x, 0, 1.6)), (0, 0, 50.0, 0, 0, 0)) for x in (.1, .3)]
    r = cm.calcular(m, "Referência")
    assert r.fator * 100 == pytest.approx(4 * math.pi * 64 * 0.54 / 1.15, rel=0.01)
    assert r.motivo.startswith("armadura na resistência")


def test_prisma_comprimido():
    """fcd = 0,85·25/1,4 = 15,18 MPa (ηfc = 1): 15,18 · 0,4 · 0,2 = 1 214 kN; barra vertical 2 Ø 8 com o aço em 2 ‰
    (400 MPa) soma 40 kN no pico e chega a fyd (43,7 kN) no patamar."""
    m = _prisma(-1000.0)
    m.nova_armadura((.2, 0, .05), (.2, 0, 1.55), 8.0, 2)
    r = cm.calcular(m, "Referência")
    assert 1214.3 * .995 <= r.fator * 1000 <= (1214.3 + 43.7 * 540 / 500) * 1.005
    g = r.gauss(-1)
    assert g["sc3"].min() == pytest.approx(-0.85 * 25 / 1.4, rel=0.005) and g["uso"].max() <= 1 + 1e-9


def _ultima(m: mo.Modelo) -> cm.ResultadoArmado:
    r = cm.calcular(m, "Referência")
    assert r.fatores == sorted(r.fatores) and r.fatores[-1] == r.fator
    assert r.motivo != cm.DIVERGIU
    # equilíbrio de cada estado: as forças internas nos nós livres são as cargas
    pl, _g, (F, _rho) = cm.montar(m, "Referência")
    s = cm.Solucao(pl, F)
    for P, u in zip(r.fatores, r.u):
        assert np.abs(s.estado(u.ravel(), None)[0] - P * s.f).max() < 0.01 * P * np.abs(s.f).sum()
    assert abs(r.fatores[r.estado_da_combinacao()] - 1) < 0.01
    return r


def test_viga_parede_de_schlaich():
    assert _ultima(ec.viga_parede_schlaich()).fator * 1000 == pytest.approx(3626, rel=0.05)


def test_viga_t_do_livro():
    r = _ultima(ec.viga_t_eurocode())
    assert r.fator * 46.32 * 36 / 8 == pytest.approx(233.0, rel=0.05)
    assert r.motivo.startswith("armadura na resistência")                       # «failure of the flexural reinforcement»


@pytest.mark.parametrize("arrancamento,estribo,livro", ((False, 12.0, 762), (False, 10.0, 719), (False, 8.0, 636), (False, 6.0, 531),
                                                        (True, 12.0, 762), (True, 10.0, 719), (True, 8.0, 642), (True, 6.0, 487)))
def test_vigas_de_leonhardt_e_walther(arrancamento, estribo, livro):
    """Tabela 6.5: modelos M4 (sem o arrancamento) e M1 (com ele). Os estribos da TA11 e da TA12 têm taxa abaixo da crítica."""
    m = ec.viga_t_ensaiada(estribo)
    m.armado.arrancamento = arrancamento
    r = _ultima(m)
    assert r.fator * 100 == pytest.approx(livro, rel=0.07)
    flexao = np.array([b.phi == 0.024 for b, *_ in r.plana.segmentos])
    if not arrancamento:                              # as de estribo fino param sem escoamento pleno da flexão
        assert (np.abs(r.sigma_s[-1][flexao]).max() > 450) == (estribo >= 10)
        return
    # ruína do modelo M1 no livro (6.2.3): flexão na TA9 e na TA10, ruptura dos estribos na TA11 e na TA12
    no_estribo = np.abs(r.sigma_s[-1][np.array([b.phi == estribo / 1000 for b, *_ in r.plana.segmentos])]).max()
    assert (no_estribo > 0.99 * 536) == (estribo < 10)


@pytest.mark.parametrize("corpo,malha,livro", (("R500m351", 0.1, 109), ("R500m351", 0.05, 98), ("R500m351", 0.025, 97),
                                               ("R500m352", 0.1, 116), ("R500m352", 0.05, 103), ("R500m352", 0.025, 101)))
def test_vigas_de_huber_com_pouco_estribo(corpo, malha, livro):
    """Tabela 6.13, modelos M0, M1 e M2 (5, 10 e 20 elementos na altura): cortante último e ruptura dos estribos."""
    m = ec.viga_pouco_estribo(corpo)
    m.malha.tamanho = malha
    r = _ultima(m)
    assert r.fator * 50 == pytest.approx(livro, rel=0.05)
    assert r.motivo.startswith("armadura na resistência")


def test_dente_gerber_ensaiado():
    """Sem o arrancamento, como o exemplo vem. Com ele dá 636 kN, 21 % acima do ensaio (D-2654)."""
    r = _ultima(ec.dente_gerber())
    assert r.fator * 100 == pytest.approx(524, rel=0.15)


def test_malha_mais_fina_pouco_muda():
    a = ec.viga_t_ensaiada(12.0)
    a.malha.tamanho = 0.055
    assert cm.calcular(a, "Referência").fator * 100 == pytest.approx(735, rel=0.07)              # M2: 735 kN


def test_recusas():
    m = ec.viga_t_ensaiada()
    m.armaduras = []
    with pytest.raises(mo.ModeloInvalido, match="desenhe as armaduras"):
        cm.calcular(m, "Referência")
    m.nova_armadura((0, 0, .1), (9, 0, .1), 10.0)
    with pytest.raises(mo.ModeloInvalido, match="sai do concreto"):
        cm.calcular(m, "Referência")


def test_arquivo_guarda_as_armaduras():
    m = ec.dente_gerber()
    volta = mo.Modelo.de_texto(m.para_texto())
    assert volta == m


def test_carga_ultima_nao_depende_da_carga_de_referencia():
    """A TA9 com a carga de referência de 100 kN e de 3 kN: a mesma carga última."""
    m = ec.viga_t_ensaiada(12.0)
    P = 100 * cm.calcular(m, "Referência").fator
    m.combinacoes[0].fatores = {ec.CASO: 0.03}
    assert 3 * cm.calcular(m, "Referência").fator == pytest.approx(P, rel=0.02)


def test_aco_sem_encruamento_e_dados_do_aco_recusados():
    """CA-60 com ftk = fyk calcula (patamar); εuk menor que a de escoamento e ftk < fyk são recusados."""
    m = ec.consolo_duplo("S1")
    m.armado = mo.ConcretoArmado(1.4, 1.15, 0.85, 600.0, 600.0)
    assert cm.calcular(m, "Referência").fator > 1
    for troca in ({"eps_uk": 0.002}, {"ftk": 500.0}):
        m.armado = mo.ConcretoArmado(**{"fyk": 600.0, "ftk": 600.0, **troca})
        with pytest.raises(mo.ModeloInvalido):
            cm.calcular(m, "Referência")


def test_estribo_fraco_sem_o_arrancamento_avisa():
    """TA12 (Ø 6 c/ 11,3): taxa de 0,42 % abaixo da crítica de 0,70 % (livro, 6.4.3)."""
    m = ec.viga_t_ensaiada(6.0)
    assert not any("6.4.3" in a for a in cm.calcular(m, "Referência").avisos)
    m.armado.arrancamento = False
    assert any("6.4.3" in a for a in cm.calcular(m, "Referência").avisos)


def test_lei_do_arrancamento_pelo_equilibrio_da_barra():
    """Eq. 3.6 contra a integração, ponto a ponto, da barra ancorada dos dois lados de uma fissura: a tensão cai 4·τb/Ø por
    metro, com τb = 2·fct no trecho elástico e fct no escoado; εm é o alongamento da barra sobre o comprimento que a ancora na
    ruptura. B500B: fy = 500, ft = 540 MPa, εu = 5 %."""
    aco, fct, phi = cm.cs.Aco(500.0, 540.0, 0.05, gama_s=1.0), 2.6, 0.010

    def alongamento(s_fissura):
        total, x, s, dx = 0.0, 0.0, s_fissura, 2e-6
        while s > 0:
            total += dx * (s / 200000 if s <= 500 else 500 / 200000 + (s - 500) / aco.Esh)
            s -= dx * 4 * (fct if s > 500 else 2 * fct) / phi
            x += dx
        return total, x
    _, comprimento = alongamento(540.0)
    for s in (200.0, 450.0, 500.0, 520.0, 540.0):
        assert float(cm.eps_m_arrancamento(np.array([s]), aco)[0]) == pytest.approx(alongamento(s)[0] / comprimento, rel=0.002)
    # na ruptura, a fração da deformação da barra nua que sobra (livro, Fig. 3.2 d: a barra perde a maior parte da ductilidade)
    assert float(cm.eps_m_arrancamento(np.array([540.0]), aco)[0]) < 0.2 * 0.05
