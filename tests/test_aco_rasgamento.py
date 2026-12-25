"""MET.12c: rasgamento em bloco e ligação por atrito. Oráculos: contas à mão pela NBR 8800:2024 (6.5.6 e 6.3.4.4), abertas em cada teste."""
from __future__ import annotations

import numpy as np
import pytest
from shapely.geometry import box

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lg
from estructo.aco import rasgamento as rg
from estructo.aco import secoes as se

A572 = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)
V310 = lt.Barra("V1", se.secao_i(0.310, 0.165, 0.0058, 0.0097, 0.010), A572)
P250 = lt.Barra("P1", se.secao_i(0.250, 0.254, 0.0086, 0.0142, 0.013), A572)


def _chapa_de_no(presos=()):
    """Chapa de 160 × 200 × 10 mm puxada para +x; furos de 20 mm em duas filas (x = 100 e 160) e duas colunas (y = 40 e 120)."""
    furos = [(np.array([x, y]), 0.020) for x in (0.100, 0.160) for y in (0.040, 0.120)]
    b = rg.blocos(box(0, 0, 0.200, 0.160), list(presos), np.array([c for c, _ in furos]), furos, np.array([1.0, 0.0]), 0.010)
    return b


def test_bloco_em_u_e_em_l_a_mao():
    """Largura de cálculo do furo: 22 mm. Corte até a borda: 100 mm, com um furo e meio: 100 − 33 = 67. U: tração entre as colunas, 80 − 22 = 58.
    L: de y = 40 à borda oposta, 120 − 22 − 11 = 87 mm, com Cts = 0,5 (duas colunas)."""
    b = _chapa_de_no()
    u = next(x for x in b if x.forma == "U")
    assert (u.agv, u.anv, u.ant, u.cts) == pytest.approx((2000, 1340, 580, 1.0))
    ls = [x for x in b if x.forma == "L"]
    assert sum((x.agv, x.anv, x.ant, x.cts) == pytest.approx((1000, 670, 870, 0.5)) for x in ls) == 2
    d = next(x for x in b if x.forma == "2L")                                                   # duas abas de 40 − 11 = 29 mm
    assert (d.agv, d.anv, d.ant, d.cts) == pytest.approx((2000, 1340, 580, 1.0))


def test_borda_presa_nao_solta_o_bloco():
    """Solda na borda para onde a força empurra: nada se solta. Na borda de baixo: só o L que sai por cima e o U. No meio: nada atravessa
    a solda, e o que resta são as abas de fora, com 29 mm de tração cada."""
    borda = lambda *p: np.array(p, float)  # noqa: E731
    assert not _chapa_de_no([borda((0.2, 0), (0.2, 0.16))])
    assert {x.forma for x in _chapa_de_no([borda((0, 0), (0.2, 0))])} == {"U", "L"}
    assert sorted((x.forma, round(x.ant)) for x in _chapa_de_no([borda((0, 0.08), (0.2, 0.08))])) == [("2L", 580), ("L", 290), ("L", 290)]


def test_abas_laterais_com_colunas_afastadas():
    """Chapa de 250 × 8 mm, uma fila de M20 (furo de 21,5 + 2 = 23,5 mm) a 35 mm da ponta e das bordas laterais, 180 mm entre colunas.
    Cada aba: corte e tração de 35 − 11,75 = 23,25 mm. Anv = Ant = 2·23,25·8 = 372 mm²; 0,6·450·372 = 100,4 < 0,6·345·560 = 115,9 kN;
    (100,4 + 167,4)/1,35 = 198,4 kN. Com uma aba só e o outro parafuso saindo sozinho são três linhas de corte: Anv = 558, Ant = 186 mm²;
    0,6·450·558 = 150,7 < 0,6·345·840 = 173,9; (150,7 + 83,7)/1,35 = 173,6 kN, que governa."""
    furos = [(np.array([0.165, y]), 0.0215) for y in (0.035, 0.215)]
    b = rg.blocos(box(0, 0, 0.200, 0.250), [], np.array([c for c, _ in furos]), furos, np.array([1.0, 0.0]), 0.008)
    rd = [(lg.rasgamento_em_bloco(1, x.agv, x.anv, x.ant, 345, 450, x.cts).rd, x.forma) for x in b]
    assert next(r for r, forma in rd if forma == "2L") == pytest.approx(198.4, abs=0.1)
    assert min(rd)[0] == pytest.approx(173.6, abs=0.1) and min(rd)[1] == "L"


def test_tres_colunas_a_do_meio_sai_com_duas_linhas():
    """Colunas a 30, 100 e 170 mm em chapa de 200 × 10, uma fila a 40 mm da ponta, furo de cálculo de 22: cada linha de corte tem 40 − 11 = 29 mm.
    L duplo com o parafuso do meio por conta própria: 4 linhas de corte e duas abas de 30 − 11 = 19 mm."""
    furos = [(np.array([0.160, y]), 0.020) for y in (0.030, 0.100, 0.170)]
    b = rg.blocos(box(0, 0, 0.200, 0.200), [], np.array([c for c, _ in furos]), furos, np.array([1.0, 0.0]), 0.010)
    assert min((x.ant, x.agv, x.anv) for x in b if x.forma == "2L") == pytest.approx((380, 1600, 1160))


def test_l_com_a_outra_coluna_saindo_sozinha():
    """Chapa de 8 mm, uma fila de M20 (furo de cálculo de 23,5) a 50 mm da ponta, 150 mm entre colunas, 26 mm até a borda livre; o outro lado é
    soldado. Três linhas de corte de 50 − 11,75 = 38,25 mm e a aba de 26 − 11,75 = 14,25: Agv = 1200, Anv = 918, Ant = 114 mm²;
    0,6·450·918 = 247,9 < 0,6·345·1200 = 248,4 kN; (247,9 + 51,3)/1,35 = 221,6 kN."""
    furos = [(np.array([0.150, y]), 0.0215) for y in (0.050, 0.200)]
    b = rg.blocos(box(0, 0, 0.200, 0.226), [np.array([[0.0, 0.0], [0.2, 0.0]])], np.array([c for c, _ in furos]), furos, np.array([1.0, 0.0]), 0.008)
    assert min(lg.rasgamento_em_bloco(1, x.agv, x.anv, x.ant, 345, 450, x.cts).rd for x in b) == pytest.approx(221.6, abs=0.1)


def _rasgamento(r: lm.Resultado) -> dict[str, lg.Conferencia]:
    return {v.elemento: v.conferencia for v in r.verificacoes if v.conferencia.titulo == "Rasgamento em bloco"}


@pytest.fixture(scope="module")
def simples():
    p = lt.Parametros(tipo=lt.CHAPA_SIMPLES, viga=V310, pilar=P250, t_chapa=8, altura_chapa=210, largura_chapa=90,
                      furos=lt.Furacao(19.05, posicoes=[(50, -70), (50, 0), (50, 70)], atrito=0.30), casos={"A": (0, 0, -60, 0, 0, 0)}, elemento=50)
    return lm.calcular(lt.montar(p))


def test_chapa_simples_so_rasga_para_baixo(simples):
    """60 kN para baixo. Furo de 20,55 + 2 = 22,55 mm. Corte: 140 + 35 = 175 mm, menos dois furos e meio; tração: 40 mm menos meio furo.
    Agv = 1400, Anv = 949, Ant = 229,8 mm²; 0,6·450·949 = 256,2 < 0,6·345·1400 = 289,8 kN → (256,2 + 103,4)/1,35 = 266,4 kN. A alma da viga
    não tem borda livre na vertical: a mesa segura."""
    c = _rasgamento(simples)
    assert set(c) == {"Chapa simples"}
    assert c["Chapa simples"].rd == pytest.approx(266.4, abs=0.2) and c["Chapa simples"].sd == pytest.approx(60, rel=0.01)


def test_mesa_da_viga_rasga_metade_de_cada_lado():
    """Emenda com talas, 50 kN·m. Mesa: cada lado da alma é um bloco em L, com a força dos dois parafusos dele. A tala, inteira, com a dos
    quatro. Mesa de 165 × 9,7, furos de 17,5 + 2 = 19,5 mm a 40 e 90 mm da ponta, a 45 mm do eixo: Agv = 90·9,7 = 873; Anv = (90 − 29,25)·9,7 = 589,3;
    Ant = (37,5 − 9,75)·9,7 = 269,2 mm² → (0,6·345·873 = 180,7 > 0,6·450·589,3 = 159,1; 159,1 + 121,1)/1,35 = 207,6 kN."""
    p = lt.Parametros(tipo=lt.EMENDA_TALAS, viga=V310, t_chapa=6.3, t_tala=12.5, altura_chapa=140, furos=lt.Furacao(16, posicoes=[(40, z) for z in (-45, 45)]),
                      furos_mesa=lt.Furacao(16, posicoes=[(x, y) for x in (40, 90) for y in (-45, 45)]), casos={"A": (0, 0, 0, 0, 50, 0)}, elemento=50)
    r = lm.calcular(lt.montar(p))
    c, par = _rasgamento(r), r.casos[0].parafusos
    m = c["V1 mesa superior"]
    um_lado = sum(par[b.nome].corte for b in r.ligacao.parafusos if b.nome[0] == "M" and b.pecas[1] == "V1 mesa superior") / 2
    assert m.rd == pytest.approx(207.6, abs=0.2) and m.sd == pytest.approx(um_lado, rel=0.02)
    assert c["Tala superior"].sd == pytest.approx(2 * um_lado, rel=0.02)


def test_deslizamento_a_mao(simples):
    """A325 de 3/4": FTb = 125 kN. Sem tração, 0,8·0,30·125 = 30 kN; com Ft,Sd = 50 kN, vezes 1 − 35/100: 19,5 kN. Serviço: 70 % do corte."""
    a325 = lg.classe("ASTM A325")
    c = lg.deslizamento(20, 0, 19.05, a325, 0.30)
    assert (c.sd, c.rd) == pytest.approx((14, 30)) and lg.deslizamento(20, 50, 19.05, a325, 0.30).rd == pytest.approx(19.5)
    assert lg.deslizamento(1, 200, 19.05, a325, 0.30).rd == 0
    assert lg.protensao(20.0, lg.classe("ASTM A490")) == 178
    v = next(v.conferencia for v in simples.verificacoes if v.elemento == "P2" and v.conferencia.titulo.startswith("Desliz"))
    assert v.sd == pytest.approx(0.7 * simples.casos[0].parafusos["P2"].corte)


def test_atrito_pede_parafuso_com_protensao_tabelada():
    p = lt.Parametros(tipo=lt.CHAPA_SIMPLES, viga=V310, pilar=P250, t_chapa=8, altura_chapa=210, largura_chapa=90,
                      furos=lt.Furacao(20, "8.8", posicoes=[(50, 0)], atrito=0.30), casos={"A": (0, 0, -60, 0, 0, 0)}, elemento=50)
    with pytest.raises(lm.LigacaoInvalida, match="protensão tabelada"):
        lm.malhar(lt.montar(p))


def test_bordas_minimas_da_tabela_16():
    assert [lg.borda_minima(d) for d in (12.7, 15.9, 19.05, 20, 22, 24, 25.4, 27, 30, 31.8, 36)] == [19, 22, 25, 26, 28, 30, 32, 34, 38, 41, 45]
