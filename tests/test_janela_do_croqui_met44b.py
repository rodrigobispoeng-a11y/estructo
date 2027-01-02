"""MET.44b na tela: abrir o croqui numa tesoura criada, desenhar, arrastar, medir e aplicar. A treliça é a de `test_croqui_da_trelica_met44b`: 12 m, 0,60 m no
apoio, 10 % e montantes a cada 2 m."""
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from test_macros_metalicas_met20d import H, VAO, _galpao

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
    j.definir_projeto(_galpao()[0])
    w = j.abrir_macro_metalica(cj.TESOURA)
    w.painel.levar({**w.painel.valores(), "altura": 0.60, "painel": 2.0})
    for p in ((0.0, 0.0, H), (VAO, 0.0, H)):
        w.quadro_3d.marcar(p)
    w.painel.botao_aplicar.click()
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


def _mouse(d, tipo, ponto, botao=Qt.MouseButton.LeftButton, teclas=Qt.KeyboardModifier.NoModifier):
    q = d.quadro
    p = q.na_tela(ponto) if isinstance(ponto, tuple) else ponto
    apertados = Qt.MouseButton.NoButton if tipo == QEvent.Type.MouseButtonRelease else botao
    QApplication.sendEvent(q, QMouseEvent(tipo, p, QPointF(q.mapToGlobal(p)), Qt.MouseButton.NoButton if tipo == QEvent.Type.MouseMove else botao, apertados, teclas))


def _clicar(d, ponto, teclas=Qt.KeyboardModifier.NoModifier):
    _mouse(d, QEvent.Type.MouseMove, ponto, Qt.MouseButton.NoButton)
    _mouse(d, QEvent.Type.MouseButtonPress, ponto, teclas=teclas)
    _mouse(d, QEvent.Type.MouseButtonRelease, ponto, teclas=teclas)


def _arrastar(d, de, para, teclas=Qt.KeyboardModifier.NoModifier):
    _mouse(d, QEvent.Type.MouseButtonPress, de)
    _mouse(d, QEvent.Type.MouseMove, ((de[0] + para[0]) / 2, (de[1] + para[1]) / 2), teclas=teclas)
    _mouse(d, QEvent.Type.MouseMove, para, teclas=teclas)
    _mouse(d, QEvent.Type.MouseButtonRelease, para, teclas=teclas)


def test_cumeeira_arrastada_prende_na_vertical_e_se_desfaz(d):
    antes = d.croqui
    _arrastar(d, (6.0, 1.20), (6.03, 1.90))
    assert cq.cumeeira(d.croqui) == pytest.approx((6.0, 1.90), abs=0.02) and cq.cumeeira(d.croqui)[0] == pytest.approx(6.0)
    assert d.altura_cumeeira.valor() == pytest.approx(cq.cumeeira(d.croqui)[1])
    assert [round(cq.linha_da_cota(x)[2], 3) for x in d.quadro.cotas_de_altura()] == [0.60, round(cq.cumeeira(d.croqui)[1], 3), 0.60]
    d.desfazer()
    assert d.croqui == antes
    d.refazer()
    assert cq.cumeeira(d.croqui)[1] > 1.8


def test_valores_do_lado_acompanham_o_arrasto_e_o_escape_os_devolve(d):
    _mouse(d, QEvent.Type.MouseButtonPress, (6.0, 1.20))
    _mouse(d, QEvent.Type.MouseMove, (6.0, 1.50))
    _mouse(d, QEvent.Type.MouseMove, (6.0, 1.90))
    assert d.altura_cumeeira.valor() == pytest.approx(cq.cumeeira(d.quadro.croqui)[1]) and d.altura_cumeeira.valor() > 1.8
    assert cq.cumeeira(d.croqui)[1] == pytest.approx(1.20)
    QTest.keyClick(d, Qt.Key.Key_Escape)
    assert d.altura_cumeeira.valor() == pytest.approx(1.20) and cq.cumeeira(d.quadro.croqui)[1] == pytest.approx(1.20)


def test_montante_arrastado_e_cadeado(d):
    k = next(k for k, b in d.croqui.barras.items() if k[0] == "M" and b.a[0] == 4.0)
    _arrastar(d, (4.0, 0.5), (4.6, 0.9))
    b = d.croqui.barras[k]
    assert b.a[0] == pytest.approx(4.6, abs=0.02) and b.b[0] == pytest.approx(b.a[0]) and b.a[1] == 0.0
    assert d.quadro.selecao == {k}
    _clicar(d, d.quadro.lugar_do_cadeado(k).center())
    assert d.croqui.barras[k].travada and d.travada.isChecked()
    x = d.croqui.barras[k].a[0]
    _arrastar(d, (x, 0.85), (x + 0.5, 0.85))
    assert d.croqui.barras[k].a[0] == x and "travada" in d.aviso.text()


def test_desenhar_com_encaixe_e_atencao(d):
    d.desenhar_barra(cq.DIAGONAL)
    _clicar(d, (4.03, 0.03))                                            # perto do nó de baixo: encaixa nele
    _clicar(d, (4.9, 1.10))                                             # em cima do banzo, longe dos nós
    k, b = list(d.croqui.barras.items())[-1]
    assert k.startswith("D") and b.a == pytest.approx((4.0, 0.0)) and b.b[1] == pytest.approx(0.60 + 0.10 * b.b[0], abs=1e-6)
    assert [a.chave for a in d.quadro.atencoes] == [k] and not d.caixa_atencao.isHidden() and "Não é recomendável" in d.atencao.text()
    d.usar(qc.SELECIONAR)
    meio = ((b.a[0] + b.b[0]) / 2, (b.a[1] + b.b[1]) / 2)
    _clicar(d, meio)
    assert d.quadro.selecao == {k} and d.funcao.valor() == cq.DIAGONAL
    d._trocar_funcao(cq.MONTANTE)
    [nova] = d.quadro.selecao
    assert nova.startswith("M") and k not in d.croqui.barras
    d.apagar()
    assert nova not in d.croqui.barras and d.caixa_atencao.isHidden()


def test_campos_de_altura_inclinacao_e_divisao(d):
    d.altura_apoio.valorAlterado.emit(1.0)
    assert cq.cumeeira(d.croqui) == pytest.approx((6.0, 1.60))
    _clicar(d, (3.2, 1.32))
    assert d.quadro.selecao == {"BS1"} and d.porcento.valor() == pytest.approx(0.10) and not d.porcento.isHidden()
    d.porcento.valorAlterado.emit(0.20)
    assert cq.cumeeira(d.croqui)[1] == pytest.approx(2.20)
    d.graus.valorAlterado.emit(0.7853981633974483)                       # 45°: 1 + 6
    assert cq.cumeeira(d.croqui)[1] == pytest.approx(7.0) and d.porcento.valor() == pytest.approx(1.0)
    d.altura_apoio.valorAlterado.emit(0.0)                               # os montantes dos apoios sumiriam
    assert "menos de 5 cm" in d.aviso.text() and d.altura_apoio.valor() == pytest.approx(1.0)


def test_janela_apagar_e_dividir_entre_dois_pontos(d):
    """Pedidos do Eng. Rodrigo de 02/01/2027. A treliça tem montantes a cada 2 m."""
    d.espacos.setValue(3)
    d.botao_dividir.click()
    assert d.quadro.ferramenta == qc.DIVIDIR and d.botao_dividir.isChecked()
    antes = d.croqui
    _clicar(d, (2.0, 0.0))
    _clicar(d, (6.0, 0.0))
    assert d.croqui == antes and "Já há divisão entre os dois pontos (D2, D3, M3)" in d.aviso.text()
    d.acoes[qc.APAGAR].trigger()
    assert d.quadro.ferramenta == qc.APAGAR and not d.botao_dividir.isChecked()
    _clicar(d, (4.0, 0.0))                                               # o nó de baixo: saem o montante e as diagonais dele
    _clicar(d, (5.0, 0.55))                                              # a D3, no meio dela, se ela não chegava naquele nó
    assert not any(k[0] in "MD" and 2.0 < (b.a[0] + b.b[0]) / 2 < 6.0 for k, b in d.croqui.barras.items())
    d.botao_dividir.click()
    _clicar(d, (2.0, 0.0))
    _mouse(d, QEvent.Type.MouseMove, (6.0, 0.0), Qt.MouseButton.NoButton)
    d.quadro.grab()                                                      # a prévia
    _clicar(d, (6.0, 0.0))
    xs = sorted(b.a[0] for k, b in d.croqui.barras.items() if k[0] == "M")
    assert xs == pytest.approx([0.0, 2.0, 2.0 + 4 / 3, 2.0 + 8 / 3, 6.0, 8.0, 10.0, 12.0])
    d.usar(qc.SELECIONAR)
    _arrastar(d, (1.8, -0.4), (6.3, 2.0))                                # a janela pega o que está inteiro dentro dela
    assert {k[0] for k in d.quadro.selecao} == {"M", "D"} and len(d.quadro.selecao) == 4 + 3
    d.acoes[qc.APAGAR].trigger()                                         # com barras escolhidas, apaga-as
    assert d.quadro.ferramenta == qc.SELECIONAR and sorted(b.a[0] for k, b in d.croqui.barras.items() if k[0] == "M") == pytest.approx([0.0, 8.0, 10.0, 12.0])


def _enter(d):
    QApplication.sendEvent(d.quadro, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))


def test_inverter_diagonais_com_enter(d):
    antes = d.croqui
    meio = {k: tuple((x + y) / 2 for x, y in zip(*b.pontas)) for k, b in antes.barras.items()}
    d.acoes[qc.INVERTER].trigger()
    _enter(d)
    assert d.croqui == antes and "Escolha ao menos uma diagonal" in d.aviso.text()
    _clicar(d, (0.0, 0.35))                                              # o montante não entra
    for k in ("D1", "D2", "D3"):
        _clicar(d, meio[k])
    _clicar(d, meio["D3"])                                               # o segundo clique tira
    assert d.quadro.selecao == {"D1", "D2"} and set(d.quadro.invertido) == {"D1", "D2"} and d.croqui == antes
    d.quadro.grab()
    _enter(d)
    assert d.croqui == cq.inverter(antes, ["D1", "D2"]) != antes and not d.quadro.selecao and not d.quadro.invertido and d.isVisible()
    d.desfazer()
    assert d.croqui == antes
    _arrastar(d, (-0.5, -0.5), (12.5, 3.0))                              # pela janela, só as diagonais
    assert d.quadro.selecao == {k for k in antes.barras if k[0] == "D"}


def test_espelhar_as_barras_selecionadas(d):
    antes = d.croqui
    d.acoes[qc.ESPELHAR].trigger()                                       # sem nada escolhido, pede as barras, e o Enter passa ao ponto
    assert d.quadro.ferramenta == qc.A_ESPELHAR and d.acoes[qc.ESPELHAR].isChecked()
    _enter(d)
    assert "Escolha antes as barras" in d.aviso.text() and d.quadro.ferramenta == qc.A_ESPELHAR
    _clicar(d, (1.0, 0.0))
    _arrastar(d, (7.5, -0.5), (12.3, 2.0))
    assert "BI1" in d.quadro.selecao and len(d.quadro.selecao) > 3
    _enter(d)
    assert d.quadro.ferramenta == qc.ESPELHAR and d.croqui == antes
    d.usar(qc.SELECIONAR)
    d.quadro.selecao = frozenset(k for k, b in antes.barras.items() if k[0] in "MD" and min(x[0] for x in b.pontas) > 6.01)
    d.apagar()                                                           # sobra a alma da metade esquerda, com os banzos inteiros
    _arrastar(d, (-0.5, -0.5), (6.3, 2.0))
    d.acoes[qc.ESPELHAR].trigger()
    assert d.quadro.ferramenta == qc.ESPELHAR
    _mouse(d, QEvent.Type.MouseMove, (6.0, 0.0), Qt.MouseButton.NoButton)
    d.quadro.grab()                                                      # a prévia
    _clicar(d, (6.0, 0.0))
    assert len(d.croqui.barras) == len(antes.barras) and d.quadro.ferramenta == qc.SELECIONAR and d.quadro.selecao
    assert cq.atencoes(d.croqui) == cq.atencoes(antes)
    d.desfazer()
    assert len(d.croqui.barras) < len(antes.barras)


def test_medir_cotar_e_pontos_de_controle(d):
    d.usar(qc.DISTANCIA)
    _clicar(d, (0.0, 0.0))
    _clicar(d, (2.0, 0.80))
    assert "Distância 2,154 m" in d.cursor.text() and "40,00 %" in d.cursor.text()          # √(2² + 0,8²)
    d.usar(qc.ANGULO)
    for p in ((2.0, 0.0), (4.0, 0.0), (2.0, 0.80)):
        _clicar(d, p)
    assert cq.angulo(d.quadro.medida[1][1], d.quadro.medida[1][0], d.quadro.medida[1][2]) == pytest.approx(90.0)
    d.usar(qc.COTA)
    for p in ((0.0, 0.0), (2.0, 0.0), (1.0, -0.7)):
        _clicar(d, p)
    assert len(d.croqui.cotas) == 1 and cq.linha_da_cota(d.croqui.cotas[0])[2] == pytest.approx(2.0)
    d.usar(qc.PONTO)
    _clicar(d, (4.0, 1.0))
    assert sum(k.startswith("BS") for k in d.croqui.barras) == 3
    _clicar(d, (4.0, 1.0))
    assert sum(k.startswith("BS") for k in d.croqui.barras) == 2
    d.usar(qc.SELECIONAR)
    d._escolher_cota(0)
    d.apagar()
    assert not d.croqui.cotas
    d.quadro.grab()


def test_botao_barra_pergunta_o_tipo(d):
    """Pedidos do Eng. Rodrigo de 02/01/2027: a cada clique, banzo, diagonal ou montante; sem os dois banzos, só o banzo."""
    for _ in range(2):
        d.acoes[qc.BARRA].trigger()
        assert d.tipos.isVisible() and [(a.text(), a.isEnabled()) for a in d.tipos.actions()] == [("Banzo", True), ("Diagonal", True), ("Montante", True)]
        d.tipos.close()
        assert d.quadro.ferramenta == qc.SELECIONAR and d.acoes[qc.SELECIONAR].isChecked()          # fechada sem escolher, nada muda
    d._fazer(lambda c: cq.apagar(c, [k for k in c.barras if k != "BI1"]))
    d.acoes[qc.BARRA].trigger()
    assert [a.isEnabled() for a in d.tipos.actions()] == [True, False, False]
    d.tipos.actions()[0].trigger()
    d.tipos.close()
    assert d.quadro.ferramenta == qc.BARRA and d.acoes[qc.BARRA].isChecked()
    _clicar(d, (0.0, 1.0))
    _clicar(d, (12.0, 1.0))
    assert set(d.croqui.barras) == {"BI1", "BS1"}                        # acima do inferior: é o superior
    assert len({qc.cor_da(f).name() for f in cq.FUNCOES}) == 4


def test_montante_de_um_clique_no_banzo(d):
    """A 5 m do apoio, com 0,60 m e 10 %: o montante tem 1,10 m, clicando no banzo de cima ou no de baixo."""
    d.desenhar_barra(cq.MONTANTE)
    _clicar(d, (5.0, 1.10))
    k = next(k for k in reversed(d.croqui.barras) if k[0] == "M")
    x = d.croqui.barras[k].a[0]
    assert k[0] == "M" and x == pytest.approx(5.0, abs=0.03) and d.croqui.barras[k].pontas == (pytest.approx((x, 0.0)), pytest.approx((x, 0.60 + 0.10 * x)))
    _clicar(d, (7.0, 0.0))
    assert len(d.croqui.barras) == len(cq.da_macro(d.conjunto).barras) + 4 and d.quadro.ferramenta == qc.BARRA          # dois montantes e as diagonais partidas; segue
    antes = d.croqui
    _clicar(d, (4.0, 0.0))
    assert d.croqui == antes and "em cima da" in d.aviso.text()


def test_ponto_digitado_e_esc(d, qtbot):
    d.desenhar_barra(cq.DIAGONAL)
    for texto in ("3;0", "@0;0,9"):
        d.coordenada.setText(texto)
        d._digitado()
    assert list(d.croqui.barras.values())[-1].pontas == ((3.0, 0.0), pytest.approx((3.0, 0.9)))
    d.coordenada.setText("5;0")
    d._digitado()
    for _ in range(4):                                                   # larga o ponto, a ferramenta e a escolha, e a janela fica
        qtbot.keyClick(d, Qt.Key.Key_Escape)
    assert d.isVisible() and d.quadro.ferramenta == qc.SELECIONAR and not d.quadro.marcados


def test_modelo_da_lista(d):
    d.modelo.definir_valor("Banzos paralelos: Warren com montantes")
    d.usar_modelo()
    assert cq.cumeeira(d.croqui) is None and not d.altura_cumeeira.isEnabled() and d.valores["contorno"] == cj.PARALELOS
    d.desfazer()
    assert cq.cumeeira(d.croqui) and d.valores["contorno"] == cj.DUAS_AGUAS


def test_aplicar_guarda_na_treliça_e_volta_aos_valores(w, monkeypatch):
    def aceitar(d):
        d._fazer(lambda c: cq.dividir(c, 8))
        d.accept()
        return d.result()
    monkeypatch.setattr(JanelaCroqui, "exec", aceitar)
    e, n = w.edificio, len(w.edificio.barras_metalicas)
    assert w.painel.botao_croqui.isVisibleTo(w.painel) and not w.painel.botao_sem_croqui.isVisibleTo(w.painel)
    w.painel.botao_croqui.click()
    [c] = e.conjuntos_metalicos
    assert c.croqui and len(c.barras) == 4 * (3 + 9 + 8) != n               # repetida nos quatro pórticos
    assert w.painel.campos["altura"].isHidden() and not w.painel.campos["diagonal"].isHidden() and w.painel.botao_sem_croqui.isVisibleTo(w.painel)
    w.painel.campos["quantidade"].setValue(2)                               # os outros valores do painel continuam valendo
    w.aplicar_macro()
    assert e.conjuntos_metalicos[0].croqui and len(e.conjuntos_metalicos[0].barras) == 40
    w.painel.botao_sem_croqui.click()
    assert not e.conjuntos_metalicos[0].croqui and not w.painel.campos["altura"].isHidden()
    for _ in range(3):
        w.principal.desfazer_modelo()
    w.recarregar()
    assert not e.conjuntos_metalicos[0].croqui and len(e.conjuntos_metalicos[0].barras) == n
