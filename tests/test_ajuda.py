"""D.4.1: botão de ajuda (ⓘ) com janela explicativa (estructo_ui/widgets/ajuda.py)."""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QEnterEvent  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QDialog, QFormLayout, QGroupBox, QLabel, QLineEdit, QVBoxLayout, QWidget,
)

from estructo_ui.tema import caminho_icone  # noqa: E402
from estructo_ui.widgets.ajuda import (  # noqa: E402
    ATRASO_ABRIR_MS, LARGURA_MAXIMA_PX, BotaoAjuda, JanelaAjuda, com_ajuda,
)

TITULO = "Classe de consequência"
TEXTO = ("Classifica o edifício pela consequência de uma falha estrutural. Na dúvida, adote CC3 "
         "(NBR 6118:2023/Em1:2026, 5.3.3).\n\nSegunda linha com mais detalhe para quebrar a largura máxima "
         "da janela explicativa e conferir a quebra automática do texto.")


def _entrar(w: QWidget) -> None:
    QApplication.sendEvent(w, QEnterEvent(QPointF(2, 2), QPointF(2, 2), QPointF(w.mapToGlobal(QPoint(2, 2)))))


def _sair(w: QWidget) -> None:
    QApplication.sendEvent(w, QEvent(QEvent.Type.Leave))


@pytest.fixture
def janela(qtbot):
    base = QDialog()
    caixa = QVBoxLayout(base)
    campo = QLineEdit()
    caixa.addWidget(campo)
    botao = BotaoAjuda(TITULO, TEXTO)
    caixa.addWidget(botao)
    qtbot.addWidget(base)
    base.show()
    qtbot.waitExposed(base)
    base.campo, base.botao = campo, botao
    return base


def test_icone_proprio_e_acessivel(janela):
    b = janela.botao
    assert caminho_icone("ajuda").exists() and not b.icon().isNull()
    assert b.accessibleName() == f"Ajuda: {TITULO}" and b.accessibleDescription() == TEXTO
    assert b.titulo() == TITULO and b.texto() == TEXTO
    assert b.toolTip() == ""          # nada de tooltip nativo por cima da janela própria
    assert b.focusPolicy() & Qt.FocusPolicy.TabFocus


def test_passar_o_mouse_abre_depois_do_atraso_e_sair_fecha(qtbot, janela):
    b = janela.botao
    _entrar(b)
    assert not b.aberta()             # não abre na hora
    qtbot.wait(ATRASO_ABRIR_MS // 3)
    assert not b.aberta()
    qtbot.waitUntil(b.aberta, timeout=ATRASO_ABRIR_MS * 4)
    assert isinstance(b.janela, JanelaAjuda) and not b.fixada
    _sair(b)
    assert b.aberta()                 # folga para levar o mouse até a janela
    qtbot.waitUntil(lambda: not b.aberta(), timeout=2000)


def test_passar_rapido_nao_abre(qtbot, janela):
    b = janela.botao
    _entrar(b)
    qtbot.wait(ATRASO_ABRIR_MS // 3)
    _sair(b)
    qtbot.wait(ATRASO_ABRIR_MS * 2)
    assert not b.aberta()


def test_entrar_na_janela_mantem_aberta_e_sair_dela_fecha(qtbot, janela):
    b = janela.botao
    _entrar(b)
    qtbot.waitUntil(b.aberta, timeout=2000)
    _sair(b)
    _entrar(b.janela)
    qtbot.wait(800)
    assert b.aberta()                 # dá para ler e copiar
    _sair(b.janela)
    qtbot.waitUntil(lambda: not b.aberta(), timeout=2000)


def test_titulo_texto_largura_e_texto_selecionavel(qtbot, janela):
    b = janela.botao
    b.click()
    j = b.janela
    assert j.rotulo_titulo.text() == TITULO and j.rotulo_texto.text() == TEXTO
    assert j.rotulo_texto.wordWrap() and j.width() <= LARGURA_MAXIMA_PX
    assert j.rotulo_texto.textInteractionFlags() & Qt.TextInteractionFlag.TextSelectableByMouse
    assert j.height() > 3 * j.rotulo_texto.fontMetrics().height()     # quebrou em várias linhas
    assert j.accessibleName() == TITULO and j.accessibleDescription() == TEXTO
    curto = BotaoAjuda("Curto", "Uma linha.")
    qtbot.addWidget(curto)
    curto.show()
    curto.click()
    assert curto.janela.width() < LARGURA_MAXIMA_PX                    # largura natural, não sempre a máxima


def test_clique_abre_fixada_e_segundo_clique_fecha(qtbot, janela):
    b = janela.botao
    b.click()
    assert b.aberta() and b.fixada
    _sair(b)
    qtbot.wait(800)
    assert b.aberta()                 # fixada não fecha ao sair com o mouse
    b.click()
    assert not b.aberta()


def test_clique_com_janela_aberta_pelo_mouse_fixa(qtbot, janela):
    b = janela.botao
    _entrar(b)
    qtbot.waitUntil(b.aberta, timeout=2000)
    b.click()
    assert b.aberta() and b.fixada


def test_teclado_tab_enter_espaco_e_esc(qtbot, janela):
    b = janela.botao
    janela.campo.setFocus()
    qtbot.keyClick(janela.campo, Qt.Key.Key_Tab)
    assert b.hasFocus()
    qtbot.keyClick(b, Qt.Key.Key_Return)
    assert b.aberta()
    qtbot.keyClick(b, Qt.Key.Key_Return)
    assert not b.aberta()
    qtbot.keyClick(b, Qt.Key.Key_Space)
    assert b.aberta()
    qtbot.keyClick(b, Qt.Key.Key_Escape)
    assert not b.aberta()
    assert janela.isVisible()         # Esc fechou só a ajuda, não o diálogo


def test_esc_com_foco_em_outro_campo_fecha_so_a_ajuda(qtbot, janela):
    b = janela.botao
    b.click()
    janela.campo.setFocus()
    qtbot.keyClick(janela.campo, Qt.Key.Key_Escape)
    assert not b.aberta() and janela.isVisible()


def test_tab_para_outro_campo_fecha(qtbot, janela):
    b = janela.botao
    b.setFocus()
    qtbot.keyClick(b, Qt.Key.Key_Space)
    assert b.aberta()
    qtbot.keyClick(b, Qt.Key.Key_Tab)
    assert not b.aberta()


def test_clique_fora_fecha_a_fixada(qtbot, janela):
    b = janela.botao
    b.click()
    qtbot.mouseClick(janela.campo, Qt.MouseButton.LeftButton)
    assert not b.aberta()


def test_janela_fica_dentro_da_tela(qtbot, janela):
    b = janela.botao
    tela = b.screen().availableGeometry()
    for canto in (tela.bottomRight() - QPoint(janela.width() - 5, janela.height() - 5),
                  tela.topLeft(), QPoint(tela.right() - 40, tela.top())):
        janela.move(canto)
        qtbot.wait(10)
        b.click()
        assert b.aberta()
        assert tela.contains(b.janela.frameGeometry()), (canto, b.janela.frameGeometry(), tela)
        b.click()


def test_definir_texto_troca_conteudo_aberto(qtbot, janela):
    b = janela.botao
    b.click()
    b.definir_texto("Outro", "Outro texto.")
    assert b.janela.rotulo_titulo.text() == "Outro" and b.janela.rotulo_texto.text() == "Outro texto."
    assert b.accessibleName() == "Ajuda: Outro"


def test_com_ajuda_em_rotulo_campo_e_grupo(qtbot):
    base = QWidget()
    form = QFormLayout(base)
    rotulo = com_ajuda("Norma", "T", "texto do rótulo")
    campo = com_ajuda(QLineEdit(), "C", "texto do campo")
    form.addRow(rotulo, campo)
    grupo = com_ajuda(QGroupBox("Corpos e juntas"), "G", "texto do grupo")
    form.addRow(grupo)
    qtbot.addWidget(base)
    base.show()
    qtbot.waitExposed(base)
    assert isinstance(rotulo.alvo, QLabel) and rotulo.alvo.text() == "Norma"
    assert rotulo.botao_ajuda.texto() == "texto do rótulo" and campo.botao_ajuda.titulo() == "C"
    assert isinstance(campo.alvo, QLineEdit)
    assert grupo.botao_ajuda.parent() is grupo and grupo.botao_ajuda.isVisible()
    # o ⓘ do grupo fica no cabeçalho, depois do título, sem cobrir o conteúdo
    assert grupo.botao_ajuda.x() > grupo.fontMetrics().horizontalAdvance("Corpos e juntas")
    assert grupo.botao_ajuda.y() < grupo.contentsRect().top() + grupo.fontMetrics().height()


def test_fechar_ao_esconder_o_botao(qtbot, janela):
    b = janela.botao
    b.click()
    janela.hide()
    assert not b.aberta()


def test_perto_da_borda_direita_da_janela_alinha_pela_direita(qtbot):
    base = QWidget()
    base.resize(500, 300)
    botao = BotaoAjuda(TITULO, TEXTO, base)
    botao.move(470, 10)
    qtbot.addWidget(base)
    base.move(0, 0)
    base.show()
    qtbot.waitExposed(base)
    botao.click()
    direita_do_botao = botao.mapToGlobal(QPoint(botao.width(), 0)).x()
    assert botao.janela.frameGeometry().right() + 1 <= direita_do_botao
