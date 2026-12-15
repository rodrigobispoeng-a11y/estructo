"""P.12c-laje: laje maciça isolada da calculadora pelo processamento das lajes do modelo (fatia 1 de lajes).

Oráculo (o do `test_fatia_laje`): laje 3,00 × 12,00 m (λ = 4) sobre vigas muito rígidas (20 × 300), só o peso
próprio 25·0,10 = 2,5 kN/m², ELU com γg = 1,4: armada em uma direção, viga biapoiada de vão lx (Bares, λ → ∞;
Carvalho e Figueiredo Filho, 4ª ed., item 3.4): md = 1,4·2,5·3,0²/8 = 3,9375 kN·m/m. A grelha concentra a carga nos
nós (alguns por cento a mais): tolerância de 6 %, a mesma declarada no teste do modelo.
"""
import pytest

from estructo.lajes import calculadora as cl

pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304", "plastifica_face_ao_eixo")      # D-377: oráculos da regra anterior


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
    # RR.11b: pelo menu a janela aparece antes e calcula logo depois
    qtbot.waitUntil(lambda: c.estado.estado == ATUALIZADO, timeout=30000)
    assert c.estado.estado == ATUALIZADO and c.tabela.rowCount() >= 2
    c.h.setValue(0.12)
    assert c.estado.estado == DESATUALIZADO and c.calcular()
    c.close()


# P.12c-laje2: lado contínuo = laje vizinha igual na mesma grelha (D-890). Oráculos do `test_fatia_laje_continuidade`
# (independentes do código): faixa em x de duas lajes 3 × 12 m sobre vigas muito rígidas, só o peso próprio 2,5 kN/m²,
# é a viga contínua de dois vãos iguais L = 3 m. (a) Sem a plastificação da grelha: X = q·L²/8 = 2,8125 kN·m/m
# (Timoshenko, método das forças), tolerância 2 %. (b) Com a plastificação padrão (EI/40 em 0,10 m junto de cada
# apoio): X ≈ 0,739 kN·m/m pelo método das forças integrado no `_forcas`, tolerância 3 %.

def _continua(**kw):
    kw = {"vao_y": 12.0, **kw}
    return cl.DadosLajeIsolada(vao_x=3.0, h=0.10, permanente=0.0, variavel=0.0, h_viga=3.0, continuos=("x1",), **kw)


def test_modelo_com_vizinha():
    proj, ed, ter, laje = cl.modelo(_continua())
    assert (len(ed.pilares), len(ter.vigas), len(ter.lajes)) == (6, 7, 2)
    assert laje.nome == "L1" and ter.lajes[1].nome == "Vizinha x1"
    proj, ed, ter, _ = cl.modelo(cl.DadosLajeIsolada(continuos=("x0", "x1", "y0", "y1")))
    assert (len(ed.pilares), len(ter.vigas), len(ter.lajes)) == (12, 16, 5)


def test_apoio_continuo_sem_plastificacao_contra_viga_continua():
    from estructo.modelo import Criterio
    from test_fatia_laje_continuidade import _m_na_faixa_do_meio
    proj, ed, ter, _ = cl.modelo(_continua())
    proj.criterios.append(Criterio("grelha_plastifica_lajes_vigas", 0.0, "edifício", ed.id))
    assert _m_na_faixa_do_meio(proj, ed, ter, 3.0) == pytest.approx(-2.5 * 9 / 8, rel=0.02)


def test_apoio_continuo_com_plastificacao_contra_metodo_das_forcas():
    from test_fatia_laje_continuidade import _forcas, _m_na_faixa_do_meio
    proj, ed, ter, _ = cl.modelo(_continua())
    assert _m_na_faixa_do_meio(proj, ed, ter, 3.0) == pytest.approx(_forcas(), rel=0.03)


def test_camada_de_continuidade_no_lado_marcado():
    from estructo.lajes import dimensionamento as dm
    lp = cl.calcular(_continua())
    assert lp.erro is None and lp.painel.apoios["x1"].vizinha == "Vizinha x1"
    cam = lp.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")
    assert cam is not None and cam.direcao == "x" and cam.face == dm.SUPERIOR and cam.ok
    assert lp.dimensionamento.camada(dm.NEGATIVA_BORDA, "x1") is None
    isolada = cl.calcular(cl.DadosLajeIsolada(vao_x=3.0, vao_y=12.0, h=0.10, permanente=0.0,
                                                variavel=0.0, h_viga=3.0))
    assert isolada.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1") is None
    assert lp.momentos.positivo["x"] < isolada.momentos.positivo["x"]


def test_lado_desconhecido():
    with pytest.raises(ValueError, match="desconhecido"):
        cl.modelo(cl.DadosLajeIsolada(continuos=("z",)))


def test_tela_continuidade(qtbot):
    """P.12c-laje5 (D-892): um combo por lado (borda simples, laje vizinha igual, engaste perfeito)."""
    from estructo_ui.ferramenta_isolada import DESATUALIZADO
    from estructo_ui.janelas.calculadora_laje import CalculadoraLaje
    c = CalculadoraLaje()
    qtbot.addWidget(c)
    assert all(cb.currentData() == "simples" for cb in c.lados.values())
    c.lados["x1"].setCurrentIndex(c.lados["x1"].findData("vizinha"))
    assert c.estado.estado == DESATUALIZADO
    assert c.dados().continuos == ("x1",) and c.calcular()
    assert any(c.tabela.item(i, 2).text() == "x1" for i in range(c.tabela.rowCount()))
    c.lados["y0"].setCurrentIndex(c.lados["y0"].findData("engaste"))
    d = c.dados()
    assert d.continuos == ("x1", "y0") and d.tipo_do_lado("x1") == "vizinha" and d.tipo_do_lado("y0") == "engaste"
    assert c.calcular() and "engaste perfeito: y0" in c.resumo.text() and "laje vizinha igual: x1" in c.resumo.text()


# P.12c-laje3: lado contínuo como engaste perfeito (decisão de 28/11/2026 no D-890). Oráculo: viga engastada-apoiada de
# vão L = 3 m (equivale à contínua de dois vãos iguais), X = q·L²/8 = 2,8125 kN·m/m só com o PP (Timoshenko,
# Resistência dos Materiais; método das forças), tolerância 2 % no modelo; no ELU (γg = 1,4) Md = 3,9375 kN·m/m, com a
# tolerância de 6 % da grelha (nós concentram a carga), a mesma do primeiro teste deste arquivo.

def test_engaste_sem_plastificacao_contra_engastada_apoiada():
    from test_fatia_laje_continuidade import _m_na_faixa_do_meio
    proj, ed, ter, _ = cl.modelo(_continua(continuidade="engaste"))
    assert _m_na_faixa_do_meio(proj, ed, ter, 3.0) == pytest.approx(-2.5 * 9 / 8, rel=0.02)


def test_engaste_no_dimensionamento():
    """P.12c-laje5 (D-892): o engaste tira a plastificação só da viga comum. Com ly = 12,00 m a linha y = 34·0,35 =
    11,90 m da malha cai na face da viga y1 (b/2 do eixo) e dá um pico de negativo no canto (4,38 contra 4,10 com
    ly = 11,90, 12,10 ou 12,20; artefato da malha registrado no D-893). O caso usa ly = 12,10 m (λ ≈ 4, o oráculo de
    λ → ∞ não muda); oráculo e tolerância são os mesmos."""
    from estructo.lajes import dimensionamento as dm
    lp = cl.calcular(_continua(continuidade="engaste", vao_y=12.1))
    cam = lp.dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")
    assert cam.md == pytest.approx(1.4 * 2.5 * 9 / 8, rel=0.06)
    viz = cl.calcular(_continua(vao_y=12.1)).dimensionamento.camada(dm.NEGATIVA_CONTINUIDADE, "x1")
    assert viz.md < cam.md


def test_continuidade_desconhecida():
    with pytest.raises(ValueError, match="continuidade"):
        cl.modelo(cl.DadosLajeIsolada(continuidade="rótula"))
