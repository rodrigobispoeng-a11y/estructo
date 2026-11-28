"""P.12c-laje: laje maciça isolada da calculadora pelo processamento das lajes do modelo (fatia 1 de lajes).

Oráculo (o do `test_fatia_laje`): laje 3,00 × 12,00 m (λ = 4) sobre vigas muito rígidas (20 × 300), só o peso
próprio 25·0,10 = 2,5 kN/m², ELU com γg = 1,4: armada em uma direção, viga biapoiada de vão lx (Bares, λ → ∞;
Carvalho e Figueiredo Filho, 4ª ed., item 3.4): md = 1,4·2,5·3,0²/8 = 3,9375 kN·m/m. A grelha concentra a carga nos
nós (alguns por cento a mais): tolerância de 6 %, a mesma declarada no teste do modelo.
"""
import pytest

from estructo.lajes import calculadora as cl


def test_oraculo_a_mao():
    assert 1.4 * 2.5 * 3.0 ** 2 / 8 == pytest.approx(3.9375)


def test_laje_em_uma_direcao_contra_a_viga_biapoiada():
    lp = cl.calcular(cl.DadosLajeIsolada(vao_x=3.0, vao_y=12.0, h=0.10, permanente=0.0, variavel=0.0, h_viga=3.0))
    assert lp.erro is None and lp.painel.uma_direcao and lp.painel.direcao_principal == "x"
    assert lp.momentos.positivo["x"] == pytest.approx(3.9375, rel=0.06)
    principal = lp.dimensionamento.camada("positivo principal")
    assert principal.md == pytest.approx(lp.momentos.positivo["x"]) and principal.ok


def test_cargas_aumentam_o_momento():
    m0 = cl.calcular(cl.DadosLajeIsolada(permanente=0.0, variavel=0.0)).momentos.positivo
    m1 = cl.calcular(cl.DadosLajeIsolada(permanente=1.0, variavel=1.5)).momentos.positivo
    assert m1["x"] > m0["x"] and m1["y"] > m0["y"]


@pytest.mark.parametrize("campo, valor, msg", [("h", 0.0, "h deve"), ("variavel", -1.0, "negativas"),
                                               ("vao_x", 0.15, "largura da viga")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        cl.modelo(cl.DadosLajeIsolada(**{campo: valor}))


def test_tela_e_botao(qtbot):
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.laje")
    j.registro.executar("calculadora.laje")
    c = j._calculadora_laje
    assert c.estado.estado == ATUALIZADO and c.tabela.rowCount() >= 2
    c.h.setValue(0.12)
    assert c.estado.estado == DESATUALIZADO and c.calcular()
    c.close()
