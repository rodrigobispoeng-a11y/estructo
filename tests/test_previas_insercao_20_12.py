"""Prévias ao inserir e texto digitado na tela (pedidos do Eng. Rodrigo de 20/12/2026):

- «todas as linhas de chamada e tags»: depois do 1º clique (a ponta da seta), a posição final do texto presa ao cursor
  também na Chamada de detalhe do modelador (a tag circular «DET. n») e na Tag do Detalhe BIM (3D);
- nuvem de revisão: depois do 1º canto, os arcos como vão ficar até o cursor (modelador e editores);
- texto e nota: o clique primeiro e o texto digitado ali, numa caixa transparente na tela (Enter conclui, Shift+Enter
  quebra a linha, clicar fora conclui, Esc cancela).

Oráculos: a prévia ocupa o retângulo dos dois cantos (nuvem) ou fica em volta do cursor (tag); o texto gravado é o
digitado, com a quebra de linha, no ponto clicado; a caixa tem a última linha de base no ponto clicado."""
from __future__ import annotations

import pytest
from PySide6.QtCore import QPointF, Qt, QTimer

from tests.test_previa_chamada import _fechar, _itens, _mover, _planta, _vista


# --- chamada de detalhe e nuvem no modelador ---------------------------------------------------------------------------
def test_modelador_chamada_de_detalhe_mostra_a_tag_presa_ao_cursor(qtbot):
    janela, planta, _ed, tipo = _planta(qtbot)
    janela.registro.executar("ver.chamada")
    planta.ponto_escolhido((1.0, 1.0))
    _mover(planta, 3.0, 2.0)
    d = planta.desenho_da_chamada()
    assert (d.tipo, d.texto, d.forma_tag) == ("Tag", "DET. 1", "Círculo")
    assert planta.previa_chamada.isVisible() and planta.previa_caixa.isVisible()
    caixa = planta.previa_caixa.path().boundingRect()
    assert caixa.contains(QPointF(3.0, 2.0))             # a tag centrada no cursor
    planta.ponto_escolhido((3.0, 2.0))
    gravado = tipo.desenhos[-1]
    assert (gravado.tipo, gravado.texto) == ("Tag", "DET. 1") and not planta.previa_chamada.isVisible()
    _fechar(janela)


def test_modelador_nuvem_mostra_os_arcos_ate_o_cursor(qtbot):
    janela, planta, _ed, _tipo = _planta(qtbot)
    janela.registro.executar("desenho.nuvem")
    planta.ponto_escolhido((1.0, 1.0))
    _mover(planta, 4.0, 3.0)
    assert planta.previa_cheia.isVisible()
    r = planta.previa_cheia.path().boundingRect()
    # os arcos entram no retângulo: a prévia cabe nele e chega às bordas
    assert r.left() == pytest.approx(1.0, abs=0.05) and r.right() == pytest.approx(4.0, abs=0.05)
    assert r.top() == pytest.approx(1.0, abs=0.05) and r.bottom() == pytest.approx(3.0, abs=0.05)
    _mover(planta, 2.0, 2.0)                              # segue o cursor
    assert planta.previa_cheia.path().boundingRect().right() == pytest.approx(2.0, abs=0.05)
    _fechar(janela)


def test_editor_nuvem_mostra_os_arcos_ate_o_cursor(qtbot):
    v = _vista(qtbot)
    assert v.iniciar_ferramenta("Nuvem de revisão", texto="1", altura_texto=3.0)
    v.clicar_ponto((1.0, 1.0))
    v._mostrar_previa((3.0, 2.0))
    caminhos = _itens(v)
    assert len(caminhos) == 1                             # sem a diagonal antiga: só os arcos preenchidos
    r = caminhos[0].boundingRect()
    assert r.left() == pytest.approx(1.0, abs=0.05) and r.right() == pytest.approx(3.0, abs=0.05)
    assert v._itens_previa[0].brush().style() != Qt.BrushStyle.NoBrush


# --- tag do Detalhe BIM -------------------------------------------------------------------------------------------------
def test_detalhe_bim_tag_mostra_o_texto_preso_ao_cursor(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    j.vista.desenhar_agora()
    ed = j.editor_bim
    ed.botao_travar.setChecked(True)
    ed.escolher_ferramenta("tag")
    ed._pontos = [("P1", (0.0, 0.0, 3.0), "PILAR P1")]    # o 1º clique na peça
    ed.moveu(500, 400)
    c = ed.camada
    assert c.previa is not None and c.previa.texto == "PILAR P1"
    _linhas, _letras, el, et = c.tracos()
    assert el and et                                      # a linha e as letras, na cor da escolha
    x, y = c.renderer.ponto_na_tela(c.previa.posicao)
    assert (x, y) == pytest.approx((500, 400), abs=1.0)    # o texto preso ao cursor
    ed.inserir_tag(ed._pontos[0], 500, 400, texto="PILAR P1")
    assert c.previa is None and [t.texto for t in ed.tags] == ["PILAR P1"]


# --- texto digitado na tela ------------------------------------------------------------------------------------------
def _caixa_aberta(vista):
    from estructo_ui.desenho2d.texto_na_tela import CaixaTextoNaTela
    return next((w for w in vista.viewport().findChildren(CaixaTextoNaTela) if not w.terminou), None)


def _digitar_quando_abrir(qtbot, vista, passos):
    """Digita na caixa quando ela abrir (o laço local da caixa roda os eventos)."""
    feitos = []

    def tentar():
        c = _caixa_aberta(vista)
        if c is None:
            QTimer.singleShot(10, tentar)
            return
        feitos.append(c)
        for p in passos:
            p(c)
    QTimer.singleShot(0, tentar)
    return feitos


def _texto(t):
    return lambda c: c.insertPlainText(t)


def _tecla(k, mods=Qt.KeyboardModifier.NoModifier):
    from PySide6.QtTest import QTest
    return lambda c: QTest.keyClick(c, k, mods)


def test_caixa_enter_conclui_e_shift_enter_quebra_a_linha(qtbot):
    from estructo_ui.desenho2d import texto_na_tela as tt
    v = _vista(qtbot)
    feitos = _digitar_quando_abrir(qtbot, v.canvas, [_texto("SHAFT"), _tecla(Qt.Key.Key_Return,
                                                                             Qt.KeyboardModifier.ShiftModifier),
                                                     _texto("VER DETALHE"), _tecla(Qt.Key.Key_Return)])
    assert tt.digitar(v.canvas, (1.0, 1.0), 0.25) == "SHAFT\nVER DETALHE"
    c = feitos[0]
    # a linha de base da última linha no ponto clicado (âncora de baixo à esquerda do texto)
    from PySide6.QtGui import QFontMetricsF
    fm = QFontMetricsF(c.font())
    p = v.canvas.mapFromScene(QPointF(1.0, 1.0))
    base = c.geometry().top() + tt.FOLGA_PX + 1 + fm.lineSpacing() + fm.ascent()
    assert base == pytest.approx(p.y(), abs=1.5) and c.geometry().left() <= p.x()
    # a maiúscula com a altura do texto na tela (0,25 m da cena × px por m)
    assert fm.capHeight() == pytest.approx(0.25 * abs(v.canvas.transform().m11()), rel=0.1)


def test_caixa_esc_cancela_e_clique_fora_conclui_sem_chegar_a_vista(qtbot):
    from PySide6.QtTest import QTest
    from estructo_ui.desenho2d import texto_na_tela as tt
    v = _vista(qtbot)
    _digitar_quando_abrir(qtbot, v.canvas, [_texto("A"), _tecla(Qt.Key.Key_Escape)])
    assert tt.digitar(v.canvas, (1.0, 1.0), 0.25) is None
    cliques = []
    v.canvas.viewport().installEventFilter(_Contador(cliques))
    _digitar_quando_abrir(qtbot, v.canvas, [_texto("B"),
                                           lambda c: QTest.mouseClick(v.canvas.viewport(), Qt.MouseButton.LeftButton,
                                                                      pos=c.geometry().bottomRight() + _desvio())])
    assert tt.digitar(v.canvas, (1.0, 1.0), 0.25) == "B"
    assert cliques == []                                  # o clique que concluiu não virou ponto na vista


def test_esc_na_caixa_cancela_a_digitacao_e_nao_fecha_o_editor_em_janela_separada(qtbot):
    """28/12/2026: com o filtro do Esc da janela principal na aplicação, o Esc fechava o editor e a caixa esperava para sempre."""
    from PySide6.QtWidgets import QApplication, QMainWindow
    from estructo_ui import teclas_globais as tg
    from estructo_ui.desenho2d import texto_na_tela as tt

    class Principal(QMainWindow):
        pass
    principal = Principal()
    qtbot.addWidget(principal)
    filtro = tg.FiltroEsc(principal)
    QApplication.instance().installEventFilter(filtro)
    try:
        v = _vista(qtbot)
        # sem a correção a caixa não fecha: o relógio a encerra com um texto, e o teste falha em vez de travar
        feitos = _digitar_quando_abrir(qtbot, v.canvas, [_texto("A"), _tecla(Qt.Key.Key_Escape),
                                                         lambda c: c.terminou or c._encerrar("o Esc não chegou")])
        assert tt.digitar(v.canvas, (1.0, 1.0), 0.25) is None
        assert feitos and v.isVisible()
    finally:
        QApplication.instance().removeEventFilter(filtro)


def _desvio():
    from PySide6.QtCore import QPoint
    return QPoint(40, 40)


class _Contador:
    def __new__(cls, lista):
        from PySide6.QtCore import QEvent, QObject

        class C(QObject):
            def eventFilter(self, _obj, evento):
                if evento.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
                    lista.append(evento.type())
                return False
        return C()


def test_modelador_texto_clica_e_digita_na_planta(qtbot):
    janela, planta, _ed, tipo = _planta(qtbot)
    janela.registro.executar("desenho.texto")
    _digitar_quando_abrir(qtbot, planta.canvas, [_texto("Shaft"), _tecla(Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier),
                                          _texto("ver detalhe"), _tecla(Qt.Key.Key_Return)])
    planta.ponto_escolhido((2.0, 3.0))
    d = tipo.desenhos[-1]
    assert (d.tipo, d.texto, tuple(d.pontos[0])) == ("Texto", "Shaft\nver detalhe", (2.0, 3.0))
    _fechar(janela)


def test_editor_texto_e_nota_clicam_e_digitam_na_tela(qtbot):
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    ed.show()
    perguntas = []
    original = ed.perguntar_texto
    ed.perguntar_texto = lambda titulo, atual="": perguntas.append((titulo, ed._texto_no_ponto is not None)) or \
        original(titulo, atual)
    assert ed.usar("Texto") is not False
    assert perguntas == []                                 # nada perguntado antes do clique
    _digitar_quando_abrir(qtbot, ed.vista.canvas, [_texto("FERROS"), _tecla(Qt.Key.Key_Return)])
    n = len(ed.vista.doc.objetos)
    ed.vista.clicar_ponto((0.5, 0.5))
    assert perguntas == [("Texto", True)]
    novo = ed.vista.doc.objetos[n].anotacao
    assert (novo.tipo, novo.texto, tuple(novo.pontos[0])) == ("Texto", "FERROS", (0.5, 0.5))
    assert ed.usar("Nota") is not False
    _digitar_quando_abrir(qtbot, ed.vista.canvas, [_texto("CONFERIR"), _tecla(Qt.Key.Key_Return,
                                                                             Qt.KeyboardModifier.ShiftModifier),
                                                   _texto("COM A FÔRMA"), _tecla(Qt.Key.Key_Return)])
    ed.vista.clicar_ponto((0.2, 0.2))
    nota = ed.vista.doc.objetos[-1].anotacao
    assert (nota.tipo, nota.texto) == ("Nota", "CONFERIR\nCOM A FÔRMA")
