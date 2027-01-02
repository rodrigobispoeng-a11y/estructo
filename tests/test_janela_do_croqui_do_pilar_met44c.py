"""MET.44c na tela: o croqui de um pilar treliçado, de pé. O pilar tem 6 m, banzos a 60 cm e a linha marcada no centro; no croqui guardado, (subida, largura)."""
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
from test_macros_metalicas_met20d import _galpao, _por

from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import croqui_trelica as cq
from estructo_ui.vista_trabalho import quadro_croqui as qc
from estructo_ui.vista_trabalho.croqui import JanelaCroqui


@pytest.fixture
def w(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    projeto, e = _galpao()
    _por(e, cj.PILAR, [(3.0, 0.0, 0.0), (3.0, 0.0, 6.0)], trelicado=cj.MONTANTES, painel=1.0)
    j.definir_projeto(projeto)
    w = j.abrir_vista_de_trabalho()
    w.abrir_macro(e.conjuntos_metalicos[0].id)
    w.principal = j
    return w


@pytest.fixture
def d(w, qtbot):
    d = JanelaCroqui(w.edificio, w.macro, w)
    qtbot.addWidget(d)
    d.show()
    qtbot.waitExposed(d)
    d.quadro.grab()
    return d


def _arrastar(d, de, para):
    q = d.quadro
    meio = tuple((a + b) / 2 for a, b in zip(de, para))
    for tipo, ponto, botao in ((QEvent.Type.MouseButtonPress, de, Qt.MouseButton.LeftButton), (QEvent.Type.MouseMove, meio, Qt.MouseButton.NoButton),
                               (QEvent.Type.MouseMove, para, Qt.MouseButton.NoButton), (QEvent.Type.MouseButtonRelease, para, Qt.MouseButton.LeftButton)):
        p = q.na_tela(ponto)
        QApplication.sendEvent(q, QMouseEvent(tipo, p, QPointF(q.mapToGlobal(p)), botao, Qt.MouseButton.NoButton if tipo == QEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton,
                                              Qt.KeyboardModifier.NoModifier))


def test_o_pilar_aparece_de_pe(d):
    q = d.quadro
    base, topo, banzo2 = q.na_tela((0.0, 0.0)), q.na_tela((6.0, 0.0)), q.na_tela((0.0, 0.3))
    assert base.x() == pytest.approx(topo.x()) and topo.y() < base.y() and banzo2.x() > base.x() and banzo2.y() == pytest.approx(base.y())
    assert q.no_plano(q.na_tela((2.5, 0.1))) == pytest.approx((2.5, 0.1))
    larguras = [round(cq.linha_da_cota(x)[2], 3) for x in q.cotas_de_altura()]
    assert larguras == [0.6, 0.6, 6.0]
    assert d.windowTitle() == "Croqui do pilar: PT1" and d.botao_aplicar.text() == "Aplicar ao pilar" and not q.atencoes


def test_travessa_arrastada_sobe_e_a_ponta_do_banzo_leva_a_largura(d):
    _arrastar(d, (3.0, 0.1), (3.4, 0.2))
    [x] = [b.a[0] for k, b in d.croqui.barras.items() if k == "M3"]
    assert x == pytest.approx(3.4, abs=0.02)
    d.desfazer()
    _arrastar(d, (6.0, 0.3), (6.02, 0.15))
    assert d.croqui.barras["BS1"].b == pytest.approx((6.0, 0.15), abs=0.015) and d.croqui.barras["BS1"].b[0] == pytest.approx(6.0)
    assert d.altura_cumeeira.valor() == pytest.approx(0.45, abs=0.015) and "não são paralelos" in d.atencao.text()


def test_coordenada_digitada_e_em_x_e_z_da_tela(d):
    d.desenhar_barra(cq.DIAGONAL)
    for texto in ("-0,3;2,5", "0,3;2,5"):
        d.coordenada.setText(texto)
        d._digitado()
    assert d.croqui.barras["D7"].pontas == (pytest.approx((2.5, -0.3)), pytest.approx((2.5, 0.3)))
    assert "D7" in d.atencao.text()
    d.usar(qc.DISTANCIA)
    d.quadro.marcar((0.0, 0.0))
    d.quadro.marcar((3.0, 0.0))
    assert "3,000 m   90,0°" in d.cursor.text() and "dZ 3,000" in d.cursor.text()


def test_barra_pergunta_o_tipo_e_a_travessa_sai_de_um_clique(d):
    d.acoes[qc.BARRA].trigger()
    assert [a.text() for a in d.tipos.actions()] == ["Banzo", "Diagonal", "Travessa"]
    d.tipos.close()
    d.desenhar_barra(cq.MONTANTE)
    d.coordenada.setText("0,3;2,5")
    d._digitado()
    assert d.croqui.barras["M7"].pontas == (pytest.approx((2.5, -0.3)), pytest.approx((2.5, 0.3)))
    d._fazer(lambda c: cq.apagar(c, ["BS1"]))
    d.coordenada.setText("-0,3;3,5")
    d._digitado()
    assert d.aviso.text() == "Desenhe antes os dois banzos: as travessas e as diagonais ficam entre eles."


def test_barra_escolhida_com_os_nomes_do_pilar(d):
    d._escolheu("BS1", False)
    assert d.caixa_barra.title() == "Barra BZ2" and d.funcao.valor() == cq.SUPERIOR and d.funcao.currentText() == "Banzo 2"
    d._escolheu("M2", False)
    assert d.caixa_barra.title() == "Barra T2" and d.funcao.currentText() == "Travessa"


def _dividir_de_novo(d, topo):
    """Apaga a alma e divide o banzo 2 da base ao topo."""
    d.quadro.selecao = frozenset(k for k in d.croqui.barras if k[0] in "MD")
    d.apagar()
    d.usar(qc.DIVIDIR)
    for h in (0.0, topo):
        d.quadro.marcar((h, 0.3))


def test_dividir_apagar_inverter_e_espelhar_no_pilar(d):
    """Pilar de 6 m e 0,60 m: até 3 m, 3 espaços com diagonais; espelhadas no nível 3 m, vão ao topo com a queda contrária."""
    antes = d.croqui
    d.botao_dividir.click()
    for h in (0.0, 6.0):
        d.quadro.marcar((h, 0.3))
    assert d.croqui == antes and d.aviso.text().startswith("Já há divisão entre os dois pontos (")
    d.espacos.setValue(3)
    d.sentido.definir_valor(cq.A_DIREITA)
    _dividir_de_novo(d, 3.0)
    assert sorted(b.a[0] for k, b in d.croqui.barras.items() if k[0] == "M") == pytest.approx([1.0, 2.0, 3.0])          # sem travessa na base
    d.quadro.selecao = frozenset(k for k in d.croqui.barras if k[0] in "MD")
    d.acoes[qc.ESPELHAR].trigger()
    d.quadro.grab()
    d.quadro.marcar((3.0, 0.0))
    assert sorted(b.a[0] for k, b in d.croqui.barras.items() if k[0] == "M") == pytest.approx([1.0, 2.0, 3.0, 4.0, 5.0])
    diagonais = {round(min(b.a[0], b.b[0])): k for k, b in d.croqui.barras.items() if k[0] == "D"}
    sobe = {h: (lambda p, q: q[1] > p[1])(*sorted(d.croqui.barras[k].pontas)) for h, k in diagonais.items()}
    assert sobe == {0: True, 1: True, 2: True, 3: False, 4: False, 5: False}
    d._fazer(lambda c: cq.inverter(c, [diagonais[5]]))
    assert sorted(d.croqui.barras[diagonais[5]].pontas)[1] == pytest.approx((6.0, 0.3))
    quantas = len(d.croqui.barras)
    d.quadro.apagou.emit("", (4.0, 0.3))
    assert quantas - len(d.croqui.barras) in (2, 3) and {"BS1", "BI1"} <= set(d.croqui.barras)


def test_travessa_nova_parte_a_diagonal_do_painel(d):
    antes = d.croqui
    d.desenhar_barra(cq.MONTANTE)
    d.quadro.marcar((2.5, 0.3))
    assert sum(k[0] == "D" for k in d.croqui.barras) == sum(k[0] == "D" for k in antes.barras) + 1
    assert not d.quadro.atencoes or "fora de um nó" not in d.atencao.text()


def test_aplicar_so_com_travessas_troca_o_perfil_delas(w, d):
    d.sentido.definir_valor(cq.NENHUMA)
    d.espacos.setValue(5)
    _dividir_de_novo(d, 6.0)
    d.accept()
    feito = d.resultado()
    assert feito.parametros["trelicado"] == cj.TRAVESSAS
    w._lancar_macro(feito)
    m = w.edificio.conjuntos_metalicos[0]
    barras = {k: next(b for b in w.edificio.barras_metalicas if b.id == i) for k, i in m.barras.items()}
    travessas = [b for k, b in barras.items() if k[0] == "T"]
    assert sorted(b.inicio[2] for b in travessas) == pytest.approx([1.2, 2.4, 3.6, 4.8, 6.0])
    assert {(b.perfil, b.articulada_inicio) for b in travessas} == {(m.parametros["travessa_rigida"], False)}
    assert w.painel.pelo_croqui and w.painel.botao_croqui.text() == "Pilar por croqui…"
    assert w.painel.campos["largura"].isHidden() and not w.painel.campos["profundidade"].isVisible() and not w.painel.campos["travessa_rigida"].isHidden()
    w.painel.botao_sem_croqui.click()
    assert not w.edificio.conjuntos_metalicos[0].croqui


def test_pecas_do_plano_aparecem_para_referencia(w, qtbot):
    from estructo.modelo.barras_metalicas import BarraMetalica
    w.edificio.barras_metalicas += [BarraMetalica("B9", inicio=(3.3, 0.0, 6.0), fim=(12.0, 0.0, 6.0), perfil="W 200 × 15,0"),
                                    BarraMetalica("B8", inicio=(3.0, 2.0, 0.0), fim=(3.0, 2.0, 6.0), perfil="W 200 × 15,0")]
    d = JanelaCroqui(w.edificio, w.macro, w)
    qtbot.addWidget(d)
    assert [(n, a) for n, a, _b in d.quadro.referencias if n in ("B9", "B8")] == [("B9", pytest.approx((6.0, 0.3)))]
    assert next(b for n, _a, b in d.quadro.referencias if n == "B9") == pytest.approx((6.0, 1.8))          # só o trecho perto do pilar
