"""P.6i3c: a sapata e a viga alavanca lançadas abrem as aplicações (editor da sapata P.6a3b e da viga alavanca
P.6a4d2c) com a forma e os pilares do modelo.

Caso (o do P.6i3a): pilares P1 em (5; 2) e P2 em (10; 2), 40 × 40, na Fundação; cobrimento da sapata fixado em 5 cm.
Oráculos à mão:
- isolada aba 0,40 em P1: B = L = 1,20, pilar de −0,20 a 0,20 no centro; h = 0,60, h0 = 0,25, folga 0,05.
  Malha ø12,5 com o espaçamento da base 2,8875/22 = 0,13125 m: vão útil 1,20 − 2·0,05 − 0,0125 = 1,0875 m,
  n = ⌈1,0875/0,13125⌉ + 1 = ⌈8,286⌉ + 1 = 10, s = 1,0875/9 = 0,120833 m;
- divisa à esquerda com aba 0,30 em P1: local u de −0,20 a 0,50 (centro 0,15), v de −0,50 a 0,50: B = 0,70, L = 1,00,
  pilar de u −0,35 a 0,05 em relação ao centro;
- VA1 25 × 60 da S1 (divisa à esquerda) ao P2: direção +x, f = 4,80 − 4,80 = 0, B1 = 0,70, A1 = 1,00, z = 5,00,
  P1 e P2 0,40 × 0,40, bw 0,25, hv 0,60, h1 0,60, h0 0,25.
"""
import pytest

from estructo.aplicacoes import alavanca as av
from estructo.aplicacoes import do_modelo as dm
from estructo.aplicacoes import sapata as sap
from estructo.modelo import sapatas as sp

from test_sapata_p6i3a import _caso


def _base():
    return sap.SapataDados(nome="X", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A",
                           malhas={"inferior_x": sap.Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                                   "inferior_y": sap.Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)},
                           pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])


def _base_va():
    return av.AlavancaDados(
        nome="X", f=0.05, p1=av.Pilar("P1", 0.20, 0.40), p2=av.Pilar("P2", 0.30, 0.30), z=4.0, B1=1.40, A1=2.60,
        h1=0.60, h0=0.25, bw=0.30, hv=0.80, cobrimento=0.05, aco="50A", fck=25.0, phi_l=16.0, n_topo=4, n_fundo=2,
        pele=av.ArranjoBarras(10.0, 2), costura=2.0e-4, phi_costura=10.0, phi_t=8.0,
        estribos_sapata=av.EstribosTrecho(0.10, 2), estribos_vao=av.EstribosTrecho(0.20, 2),
        principal=av.ArranjoBarras(12.5, 10, 0.14), distribuicao=av.ArranjoBarras(8.0, 5, 0.25))


def _sapata(tipo="Isolada", aba=0.40, lado="Esquerda"):
    ed, fund, s0 = _caso()
    fund.sapatas.remove(s0)
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1"], tipo, aba=aba, lado_divisa=lado, nome="S1")
    s.cobrimento = 0.05
    fund.sapatas.append(s)
    return ed, fund, s


def test_quantidade_no_vao():
    assert dm.quantidade_no_vao(1.0875, 0.13125) == pytest.approx((10, 1.0875 / 9))
    assert dm.quantidade_no_vao(1.0, 0.25) == pytest.approx((5, 0.25))          # vão múltiplo: s fica
    with pytest.raises(ValueError):
        dm.quantidade_no_vao(-0.1, 0.1)


def test_dados_da_isolada():
    ed, fund, s = _sapata()
    d = dm.dados_da_sapata(ed, fund.id, s, _base())
    assert d.nome == "S1" and (d.B, d.L, d.h, d.h0, d.folga) == pytest.approx((1.2, 1.2, 0.6, 0.25, 0.05))
    assert d.cobrimento == pytest.approx(0.05) and d.aco == "50A" and d.fck == pytest.approx(ed.fck_fundacoes)
    (nome, contorno), = d.pilares
    assert nome == "P1" and [c for q in contorno for c in q] == pytest.approx([-0.2, -0.2, 0.2, -0.2, 0.2, 0.2,
                                                                              -0.2, 0.2])
    for chave in ("inferior_x", "inferior_y"):
        m = d.malhas[chave]
        assert (m.phi, m.n, m.s) == pytest.approx((12.5, 10, 0.120833), abs=1e-6)
    assert not sap.validar(d)


def test_dados_da_divisa_com_o_pilar_fora_do_centro():
    ed, fund, s = _sapata("Divisa", 0.30, "Esquerda")
    d = dm.dados_da_sapata(ed, fund.id, s, _base())
    assert (d.B, d.L) == pytest.approx((0.70, 1.00))
    us = [q[0] for q in d.pilares[0][1]]
    assert (min(us), max(us)) == pytest.approx((-0.35, 0.05))
    assert not sap.validar(d)


def test_sapata_reta_sem_h0_nem_folga():
    ed, fund, s = _sapata()
    s.altura_borda = s.altura
    d = dm.dados_da_sapata(ed, fund.id, s, _base())
    assert d.h0 is None and d.folga is None


def test_aco_ca60_e_recusa():
    assert dm.aco_do_fyk(None) == "50A" and dm.aco_do_fyk(600) == "60A"
    with pytest.raises(ValueError):
        dm.aco_do_fyk(450)


def _com_va(equilibrio="P2", lado="Esquerda"):
    ed, fund, s = _sapata("Divisa", 0.30, lado)
    if equilibrio == "S2":
        s2 = sp.sapata_sob_pilares(ed, fund.id, ["P2"], "Isolada", aba=0.40, nome="S2")
        s2.cobrimento = 0.05
        fund.sapatas.append(s2)
        equilibrio = s2.id
    va = sp.viga_alavanca_entre(ed, fund, s.id, equilibrio, 0.25, 0.60, "VA1")
    fund.vigas_alavanca.append(va)
    return ed, fund, s, va


def test_dados_da_viga_alavanca_ate_um_pilar():
    ed, fund, s, va = _com_va()
    d, d2 = dm.dados_da_viga_alavanca(ed, fund, va, _base_va(), _base())
    assert d2 is None
    assert d.nome == "VA1" and (d.f, d.B1, d.A1, d.z) == pytest.approx((0.0, 0.70, 1.00, 5.00))
    assert (d.p1.bx, d.p1.by, d.p2.bx, d.p2.by) == pytest.approx((0.4, 0.4, 0.4, 0.4))
    assert (d.bw, d.hv, d.h1, d.h0, d.cobrimento) == pytest.approx((0.25, 0.60, 0.60, 0.25, 0.05))
    # principal ø12,5 a 0,14 em B1: vão 0,70 − 0,10 − 0,0125 = 0,5875 → n = ⌈4,196⌉ + 1 = 6, s = 0,1175
    assert (d.principal.n, d.principal.s) == pytest.approx((6, 0.1175))
    # distribuição ø8 a 0,25 em A1: vão 1,00 − 0,10 − 0,008 = 0,892 → n = ⌈3,568⌉ + 1 = 5, s = 0,223
    assert (d.distribuicao.n, d.distribuicao.s) == pytest.approx((5, 0.223))
    assert d.phi_l == 16.0 and d.estribos_vao == av.EstribosTrecho(0.20, 2)       # o resto vem da base
    assert not av.validar(d)


def test_dados_da_viga_alavanca_ate_uma_sapata():
    ed, fund, s, va = _com_va("S2")
    d, d2 = dm.dados_da_viga_alavanca(ed, fund, va, _base_va(), _base())
    assert d2 is not None and d2.nome == "S2" and (d2.B, d2.L) == pytest.approx((1.2, 1.2))
    assert d.z == pytest.approx(5.0) and d.p2.id == "P2"



def test_sapata_do_equilibrio_girada_vai_para_a_direcao_da_viga():
    """S2 1,00 × 1,60 (B × L locais) girada de 90°: na direção da viga (+x) ela mede 1,60, e na transversal 1,00; o
    P2 40 × 40 fica no centro."""
    import math
    ed, fund, s, va = _com_va("S2")
    s2 = next(x for x in fund.sapatas if x.nome == "S2")
    s2.contorno = [(-0.5, -0.8), (0.5, -0.8), (0.5, 0.8), (-0.5, 0.8)]
    s2.angulo = math.pi / 2
    _d, d2 = dm.dados_da_viga_alavanca(ed, fund, va, _base_va(), _base())
    assert (d2.B, d2.L) == pytest.approx((1.6, 1.0))
    xs = [q[0] for q in d2.pilares[0][1]]
    assert (min(xs), max(xs)) == pytest.approx((-0.2, 0.2))


def test_viga_alavanca_na_diagonal_e_recusada():
    """P2 levado a (10; 5): o eixo da VA fica inclinado em relação à S1 (alinhada com x): o editor não representa."""
    ed, fund, s, va = _com_va()
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    p2.y = 5.0
    with pytest.raises(ValueError, match="direção da viga"):
        dm.dados_da_viga_alavanca(ed, fund, va, _base_va(), _base())


@pytest.mark.parametrize("lado, motivo", [("Direita", "não fica atrás"), ("Abaixo", "não fica atrás"),
                                          ("Acima", "não fica atrás")])
def test_divisa_do_lado_errado_e_recusada(lado, motivo):
    """Revisão P.6i3c: VA do P1 ao P2 (+x). Divisa à direita: a borda de trás (x = 4,50) fica a 0,30 da face do P1
    (4,80), f = 0,30 ≠ 0. Divisa abaixo ou acima: em x a sapata tem aba 0,30 dos dois lados, f = 0,30 também (e ela
    nem é simétrica na transversal)."""
    ed, fund, s, va = _com_va(lado=lado)
    with pytest.raises(ValueError, match=motivo):
        dm.dados_da_viga_alavanca(ed, fund, va, _base_va(), _base())


def test_divisa_fora_do_centro_na_transversal_e_recusada():
    """Divisa à esquerda em B × L 0,70 × 1,00 deslocada 0,10 em y local: f = 0, mas o centro transversal da sapata
    (2,10) não é o do P1 (2,00)."""
    ed, fund, s, va = _com_va()
    s.contorno = [(u, v + 0.10) for u, v in s.contorno]
    with pytest.raises(ValueError, match="centrada"):
        dm.dados_da_viga_alavanca(ed, fund, va, _base_va(), _base())

# --- tela ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, fund, s, va = _com_va()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[ed]))
    j._edificio_de_trabalho = lambda: ed
    return j, ed, fund, s, va


def test_armaduras_sapata_com_a_sapata_selecionada(janela):
    j, ed, fund, s, va = janela
    j._selecao_3d = [s.id]
    assert j.abrir_sapata()
    w = j._janela_sapata
    assert w.nome.text() == "S1" and (w.B.value(), w.L.value()) == pytest.approx((70.0, 100.0))
    assert w.trapezoidal.isChecked() and w.folga.value() == pytest.approx(5.0)
    assert "não dimensionada" in w.windowTitle()
    w.close()


def test_armaduras_viga_alavanca_com_a_viga_selecionada(janela):
    j, ed, fund, s, va = janela
    j._selecao_3d = [va.id]
    assert j.abrir_alavanca()
    w = j._janela_alavanca
    assert (w.geo["z"].value(), w.geo["B1"].value(), w.geo["A1"].value()) == pytest.approx((500.0, 70.0, 100.0))
    assert (w.geo["bw"].value(), w.geo["hv"].value()) == pytest.approx((25.0, 60.0))
    w.close()


def test_sem_selecao_abre_o_caso_de_partida(janela):
    j, ed, fund, s, va = janela
    j._selecao_3d = []
    assert j.abrir_sapata()
    assert j._janela_sapata.B.value() == pytest.approx(200.0)
    j._janela_sapata.close()
