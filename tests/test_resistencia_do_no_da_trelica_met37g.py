"""MET.37g: a resistência das chapas de nó e das soldas da treliça de banzos em U, contra contas feitas à mão (passo a passo nos comentários)."""
import math

import numpy as np
import pytest

from estructo.aco import chapa_de_no as cn
from estructo.aco import no_da_trelica as nt
from estructo.aco.materiais import aco

A36 = aco("ASTM A36")                    # fy 250, fu 400


def _quadrada(t=9.5):
    """Chapa de 200 × 150 soldada embaixo, com a barra de prumo saindo do meio."""
    return cn.Chapa(((-100.0, 20.0), (100.0, 20.0), (100.0, 170.0), (-100.0, 170.0)), t, A36, (((-100.0, 20.0), (100.0, 20.0)),), 5.0)


def _duas(cordoes=4, perna=3.0, cobre=80.0):
    # 2 L 50 × 50 × 5: 480 mm² cada, centro geométrico a 14 mm da face presa
    q = cn.Cantoneiras(480.0 * cordoes / 2, 5.0, 14.0, perna, cordoes, A36)
    return cn.Ponta((0.0, 60.0), (0.0, 1.0), cobre, 50.0, cantoneiras=q)


def _por_nome(saida):
    return {x.titulo: x for x in saida}


def test_as_duas_cantoneiras_de_costas_na_chapa():
    x = _por_nome(cn.da_barra(_quadrada(), _duas(), 60.0, 30.0))
    # quatro cordões de 80 mm, garganta 0,7071·3 = 2,1213: 0,6·485·320·2,1213/1,35 = 146 326 N
    assert x["Solda das cantoneiras na chapa"].rd == pytest.approx(146.33, abs=0.02) and x["Solda das cantoneiras na chapa"].sd == 60.0
    # quatro linhas de 80 mm em aba de 5: Agv = 1600; 0,6·250·1600/1,1 = 218 182; 0,6·400·1600/1,35 = 284 444
    assert x["Aba das cantoneiras junto da solda"].rd == pytest.approx(218.18, abs=0.01)
    # o retângulo de 80 × 50 da chapa: Agv = 2·80·9,5 = 1520, Ant = 475: (0,6·250·1520 + 400·475)/1,35 = (228 000 + 190 000)/1,35
    assert x["Rasgamento da chapa junto das cantoneiras"].rd == pytest.approx(309.63, abs=0.01)
    # Ct = 1 − 14/80 = 0,825 (a parte presa, 250/480 = 0,52, é menor); 0,825·960·400/1,35 = 234 667
    assert x["Cantoneiras, na seção da solda"].rd == pytest.approx(234.67, abs=0.01)
    # Whitmore: 50 + 2·80·tan 30° = 142,38, que cabe nos 200 da chapa; 142,38·9,5·250/1,1 = 307 408
    assert x["Tração na chapa de nó"].rd == pytest.approx(307.41, abs=0.02)
    # a faixa vai do começo da ligação à solda: 40 mm, K = 1,2; r = 9,5/√12 = 2,7424; 48/2,7424 = 17,5 < 25: sem flambagem
    assert x["Flambagem da chapa de nó"].rd == pytest.approx(307.41, abs=0.02) and x["Flambagem da chapa de nó"].sd == 30.0


def test_uma_cantoneira_por_chapa_leva_dois_cordoes():
    x = _por_nome(cn.da_barra(_quadrada(), _duas(cordoes=2), 30.0, 0.0))
    assert x["Solda das cantoneiras na chapa"].rd == pytest.approx(146.33 / 2, abs=0.01)
    assert x["Cantoneiras, na seção da solda"].rd == pytest.approx(234.67 / 2, abs=0.01)


def test_o_filete_longo_perde_resistencia():
    # 6.2.2.2 d): 3 mm com 600 mm são 200 pernas: 1,2 − 0,4 = 0,8; com 1200 são 400: conta 180 pernas em 400
    assert [cn.filete_longo(x, 3.0) for x in (300.0, 600.0, 900.0, 1200.0)] == pytest.approx([1.0, 0.8, 0.6, 0.45])


def test_as_medidas_do_filete_so_aparecem_quando_nao_servem():
    assert not {x.titulo for x in cn.da_barra(_quadrada(), _duas(), 1.0, 1.0)} & {"Comprimento mínimo do filete", "Perna mínima do filete", "Perna máxima do filete"}
    curta = _por_nome(cn.da_barra(_quadrada(), _duas(cobre=30.0), 1.0, 1.0))
    assert curta["Comprimento mínimo do filete"].rd == 40.0 and not curta["Comprimento mínimo do filete"].ok
    grossa = _por_nome(cn.da_barra(_quadrada(), _duas(perna=6.0), 1.0, 1.0))
    assert grossa["Perna máxima do filete"].rd == 5.0 and not grossa["Perna máxima do filete"].ok


def test_a_alma_do_banzo_pela_forca_num_ponto_e_numa_linha():
    # Johansen: a placa comprida apoiada nos dois lados, com a mesma resistência nas duas faces e a força num ponto, aguenta (4 + 2·π)·mp
    mp = 250 * 4.75 ** 2 / 4                                  # 1410,2 N·mm/mm
    assert nt.flexao_da_alma(0.0, 190.0, 4.75, 250.0) == pytest.approx((4 + 2 * math.pi) * mp / 1.1 / 1e3)
    # a linha de 200 mm: dos lados, o giro em cada apoio e na linha é δ/95; 2 lados · 200 · mp · (1/95) = 4·200/190 · mp a mais (no apoio simples não há trabalho)
    assert nt.flexao_da_alma(200.0, 190.0, 4.75, 250.0) == pytest.approx((4.2105 + 10.2832) * 1410.15 / 1100, abs=2e-3)        # 18,58 kN
    # sem a alma de um dos lados some um leque
    assert nt.flexao_da_alma(200.0, 190.0, 4.75, 250.0, 1) == pytest.approx((4.2105 + 5.1416) * 1410.15 / 1100, abs=2e-3)
    # com a compressão de 0,55·fy/γa1, n = 0,5: 1,3·(1 − 0,5) = 0,65
    assert nt.flexao_da_alma(200.0, 190.0, 4.75, 250.0, 2, 0.55) == pytest.approx(0.65 * 18.580, abs=2e-3)


def test_o_mecanismo_da_alma_nunca_passa_do_retangular():
    from estructo.aco import alma_fora_do_plano as af
    for comprimento in (50.0, 200.0, 600.0):
        retangular = af.flexao_da_alma(0.19, 0.00475, 0.0, comprimento / 1000, 250.0)
        assert 0.9 * retangular < nt.flexao_da_alma(comprimento, 190.0, 4.75, 250.0) <= retangular


def test_a_forca_e_o_momento_na_alma_se_somam():
    # MRd = 0,5·L·N (NBR 16239, Tabela 22) = 0,5·0,2·18,580 = 1,858 kN·m; só com os lados, 0,1·4,2105·1410,15/1,1/1000 = 0,540
    assert nt.momento_da_alma(200.0, 190.0, 4.75, 250.0) == pytest.approx(1.858, abs=1e-3)
    assert nt.momento_da_alma(200.0, 190.0, 4.75, 250.0, 1) == pytest.approx(0.5398, abs=1e-4)
    # a linha de mais de dois vãos e meio vale como a de 475 mm
    assert nt.momento_da_alma(900.0, 190.0, 4.75, 250.0) == pytest.approx(nt.momento_da_alma(475.0, 190.0, 4.75, 250.0))
    x = nt.na_alma(-5.0, 0.929, 200.0, 190.0, 4.75, A36)
    assert x.aproveitamento == pytest.approx(5.0 / 18.580 + 0.5, abs=1e-3)


@pytest.mark.parametrize("vaos", [0.5, 1.0, 2.5, 3.0])
def test_o_momento_da_alma_pela_analise_limite(vaos):
    """Oráculo independente: o maior momento que a placa equilibra, por programação linear. A malha grossa erra para mais, e o erro se mede na força, que tem valor exato."""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("conferir_alma_met37g", Path(__file__).parents[1] / "tools/bench/conferir_alma_met37g.py")
    la = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(la)
    mp, L = 250 * 4.75 ** 2 / 4 / 1.1 / 1e3, vaos * 190.0
    forca, momento = la.limite(vaos, False, 6), la.limite(vaos, True, 6)
    exata = nt.flexao_da_alma(L, 190.0, 4.75, 250.0) / mp
    assert 1.0 <= forca / exata < 1.3
    assert nt.momento_da_alma(L, 190.0, 4.75, 250.0) / (mp * 0.19) <= momento * exata / forca


def test_a_alma_junto_da_solda():
    # 3 mm: 2·3·0,6·250/1,1 = 818 N/mm; dobrada a frio (NBR 14762): 2·3·0,75·400/2 = 900; governa a primeira
    x = nt.alma_na_solda(0.3, 0.4, 3.0, A36)
    assert (x.sd, x.rd, x.item) == (pytest.approx(0.5), pytest.approx(0.8182, abs=1e-4), "6.5.5")
    # no aço com fu/fy menor, governa a dos dobrados: fy 345, fu 450: 2·3·min(188,2; 200; 168,75) = 1012,5
    assert (y := nt.alma_na_solda(0.3, 0.4, 3.0, aco("ASTM A572 Gr. 50"))).rd == pytest.approx(1.0125) and y.item.startswith("NBR 14762")
    assert nt.alma_na_solda(0.3, 0.4, 6.0, aco("ASTM A572 Gr. 50")).item == "6.5.5"


def test_o_que_chega_a_alma_de_cada_perfil():
    c = _quadrada()
    # 40 kN puxando de prumo e 30 kN ao longo, com a linha de ação pela origem, 20 mm abaixo da solda: M = 30·20 = 600 kN·mm
    [(n, m, pontas, comp)] = nt.por_apoio(c, [[(30.0, 40.0)]], [(0.0, 0.0)])
    assert (float(n[0]), abs(float(m[0])), comp) == pytest.approx((40.0, 0.6, 200.0))
    # fluxo nas pontas: 40/200 ± 6·600/200² = 0,2 ± 0,09
    assert sorted(pontas[0, :, 1]) == pytest.approx([0.11, 0.29]) and pontas[0, :, 0] == pytest.approx([0.15, 0.15])


def test_a_solda_de_topo_na_aba_vale_pela_peca_mais_fina():
    # a aba de 4,75: 0,29 kN/mm de tração contra 4,75·250/1,1 = 1079,5 N/mm
    x, _k = nt.de_topo(_quadrada(9.5), 4.75, A36, [[(30.0, 40.0)]], [(0.0, 0.0)])
    assert (x.sd, x.rd) == (pytest.approx(0.29), pytest.approx(1.0795, abs=1e-4))


def _canto(cosseno=math.cos(math.radians(45))):
    return nt.Canto(200.0, 75.0, 5.0, 20.0, cosseno, A36)


def test_o_canto_em_meia_esquadria():
    # costas: 195 mm a 2,5 mm do fundo; abas: 72,5 mm (de 2,5 a 75), esticadas por 1/cos 45° = 1,41421 até 102,530: total 400,061 mm
    x = {c.titulo: c for c, _k in nt.no_canto(_canto(), [(0.0, 0.0, 0.0)], [(0.0, 0.0, 0.0)])}
    assert all(c.sd == 0 for c in x.values())
    # centro das linhas a 2·102,530·51,265/400,061 = 26,277 das costas; o eixo do perfil fica a 17,5·1,41421 = 24,749: excentricidade 1,528 mm
    # Iu (de u²) = 2·(102,530³/12 + 102,530·24,988²) + 195·26,277² = 2·(89 820 + 64 020) + 134 643 = 442 323 mm³
    # N = 50 kN no eixo do perfil, do lado das costas: σ nelas = (50 000/400,061 + 50 000·1,528·26,277/442 323)/5 = (124,98 + 4,54)/5 = 25,90
    x = {c.titulo: c for c, _k in nt.no_canto(_canto(), [(0.0, 0.0, 50.0)], [(0.0, 0.0, 0.0)])}
    assert x[nt.CANTO_NORMAL].sd == pytest.approx(25.90, abs=0.01)
    assert x[nt.CANTO_NORMAL].rd == pytest.approx(227.27, abs=0.01) and x[nt.CANTO_CORTE].rd == pytest.approx(136.36, abs=0.01)


def test_o_canto_com_momento_e_com_cortante():
    # momento fora do plano, de 1 kN·m: Iw = 195³/12 + 2·102,530·97,5² = 617 906 + 1 949 352 = 2 567 258 mm³; σ = 1e6·97,5/2 567 258/5 = 7,596
    x = {c.titulo: c for c, _k in nt.no_canto(_canto(), [(0.0, 0.0, 0.0)], [(1.0, 0.0, 0.0)])}
    assert x[nt.CANTO_NORMAL].sd == pytest.approx(7.596, abs=0.002) and x[nt.CANTO_CORTE].sd == pytest.approx(0.0)
    # no plano, de 1 kN·m: na ponta da aba, 1e6·76,253/442 323/5 = 34,48
    x = {c.titulo: c for c, _k in nt.no_canto(_canto(), [(0.0, 0.0, 0.0)], [(0.0, 1.0, 0.0)])}
    assert x[nt.CANTO_NORMAL].sd == pytest.approx(34.48, abs=0.01)
    # cortante no plano, sem torção (o braço seria em w, e o grupo é simétrico nele): 20 000/400,061/5 = 10,0
    x = {c.titulo: c for c, _k in nt.no_canto(_canto(), [(20.0, 0.0, 0.0)], [(0.0, 0.0, 0.0)])}
    assert x[nt.CANTO_CORTE].sd == pytest.approx(10.0, abs=0.01)


def test_o_momento_no_canto_segue_a_estatica():
    """A tração de 50 kN e o momento que a leva de volta ao centro das linhas: tensão igual em todo o contorno."""
    c = _canto()
    ls = [np.array(q) for q in c.linhas()]
    comp = [np.linalg.norm(q[1] - q[0]) for q in ls]
    g = sum(l * q.mean(0) for l, q in zip(comp, ls)) / sum(comp)
    # a força (0, 0, N) em g vale, no eixo, M = g × F = (g_w·N, −g_u·N, 0)
    f, m = (0.0, 0.0, 50.0), np.cross([g[0] / 1000, g[1] / 1000, 0.0], (0.0, 0.0, 50.0))
    x = {q.titulo: q for q, _k in nt.no_canto(c, [f], [m])}
    assert x[nt.CANTO_NORMAL].sd == pytest.approx(50e3 / sum(comp) / 5.0) and x[nt.CANTO_CORTE].sd == pytest.approx(0.0, abs=1e-9)
