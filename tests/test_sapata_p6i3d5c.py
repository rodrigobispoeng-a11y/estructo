"""P.6i3d5c: a malha inferior calculada (envoltória do P.6i3d5a) levada ao editor da sapata (P.6i3c).

Caso do P.6i3d5a: S1 2,00 × 2,00, h = 0,50, cobrimento 5 cm, ELU com N = 1000 kN no P1. A envoltória dá 20 Ø 10 nas
duas direções; a largura útil é 2,00 − 2·0,05 − 0,010 = 1,89 m, então s = 1,89/19 = 0,099474 m (à mão). A mesma
largura útil é a do editor (`do_modelo.quantidade_no_vao`), e o editor recebe exatamente n = 20, Ø 10 e s = 0,099474.
"""
import pytest

from estructo.aplicacoes import do_modelo as dm
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo_ui.janelas.sapata import dados_iniciais
from tests.test_sapata_p6i3d5a import CAR, ELU, _sapata

S = 1.89 / 19


def _arm():
    ed, fund, s = _sapata()
    r = sk.calcular_sapata(ed, fund.id, s, [CAR, ELU], 25.0, 18.0)
    return ed, fund, s, {e: a for e, (a, _c) in r.armadura.items()}


def test_dados_com_a_armadura_calculada():
    ed, fund, s, arm = _arm()
    d = dm.dados_da_sapata(ed, fund.id, s, dados_iniciais(), armadura=arm)
    for chave in ("inferior_x", "inferior_y"):
        m = d.malhas[chave]
        assert (m.phi, m.n) == (10.0, 20) and m.s == pytest.approx(S)
    sem = dm.dados_da_sapata(ed, fund.id, s, dados_iniciais())
    assert {k: v for k, v in sem.malhas.items() if not k.startswith("inferior")} == \
        {k: v for k, v in d.malhas.items() if not k.startswith("inferior")}         # as outras malhas não mudam


def test_alinhada_com_a_viga_nao_usa_a_armadura():
    """Com `eixo_x` (alinhamento com a viga alavanca) B e L podem trocar: a armadura calculada não entra."""
    ed, fund, s, arm = _arm()
    d = dm.dados_da_sapata(ed, fund.id, s, dados_iniciais(), eixo_x=(0.0, 1.0), armadura=arm)
    assert d.malhas == dm.dados_da_sapata(ed, fund.id, s, dados_iniciais(), eixo_x=(0.0, 1.0)).malhas


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    ed, fund, s = _sapata()
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(edificios=[ed]))
    j._edificio_de_trabalho = lambda: ed
    return j, ed, fund, s


def test_calcular_e_abrir_no_editor(janela):
    """Sem cálculo: armadura de partida. Depois de Calcular sapata (ELU1 = 1,4·714,3 ≈ 1000 kN): Armaduras › Sapata
    abre com 13 Ø 12,5 c/ 15,7 cm do motor do SapataCalc (até a revisão de 23/11/2026, 20 Ø 10 c/ 9,9 cm do porte
    P.6i3d). Mudou a sapata (h1): o cálculo deixa de valer e volta a de partida."""
    j, ed, fund, s = janela
    j._selecionar_do_3d(frozenset({s.id}))
    assert j.armadura_calculada_da_sapata(s) is None
    w = j.calcular_sapata_selecionada({("P1", "G"): Esforcos(N=714.3)})
    assert w is not None and w.resultado.erro is None
    # revisão de 23/11/2026 (item 1 da fila de otimização, aprovado pelo Eng. Rodrigo): o cálculo da janela é o do
    # motor do SapataCalc, e a armadura guardada é a envoltória dele (a mesma do processamento global)
    arm = j.armadura_calculada_da_sapata(s)["malhas"]
    assert arm["inferior_x"].n == 13 and arm["inferior_y"].n == 13
    w.calcular()                                         # recalcular atualiza pelo sinal
    assert j.armadura_calculada_da_sapata(s)["malhas"]["inferior_x"].n == 13
    j._selecao_3d = [s.id]
    assert j.abrir_sapata()
    ed_sap = j._janela_sapata
    m = ed_sap.dados().malhas["inferior_x"]
    assert (m.phi, m.n) == (12.5, 13) and m.s == pytest.approx(1.8875 / 12, abs=1e-4)   # espaçamento do SapataCalc
    assert "armaduras do SapataCalc" in ed_sap.windowTitle() and "não dimensionada" not in ed_sap.windowTitle()
    ed_sap.close()
    p1 = next(p for p in ed.pilares if p.id == "P1")
    p1.lances[0].b = 0.50                                # seção do pilar mudou: o cálculo deixa de valer
    assert j.armadura_calculada_da_sapata(s) is None
    p1.lances[0].b = 0.40
    assert j.armadura_calculada_da_sapata(s) is not None
    s.altura = 0.60
    assert j.armadura_calculada_da_sapata(s) is None
    assert j.abrir_sapata() and "não dimensionada" in j._janela_sapata.windowTitle()
    j._janela_sapata.close()
    w.close()
