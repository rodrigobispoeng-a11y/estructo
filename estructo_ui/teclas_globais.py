"""Esc e repetir comando no programa todo (pedidos do Eng. Rodrigo, 22/11/2026 20h25 Cuiabá).

- «Depois de usar um comando e concluir, clicar com o direito do mouse ou Enter repete esse último comando, inclusive
  reabre janelas de diálogo, se essa foi a última ação»: todo comando executado pelo registro (ribbon, atalho, busca,
  linha de comando) passa a ser o último comando (`repetivel`), não só os de desenho na planta (PLA-50).
- «O botão Esc cancela, inclusive fecha janelas de diálogo»: `FiltroEsc` fecha a janela solta (resultados, faixas,
  calculadoras, 3D) que estiver ativa e, na janela principal com o foco fora da planta, cancela o comando em curso. As
  caixas de diálogo (QDialog) já fecham com o Esc sem gravar; os editores de desenho que perguntam antes de descartar
  um desenho editado continuam perguntando (proteção do trabalho, D-511).
- Calculadoras (pedido de 22/11/2026 20h35): com um elemento em verificação (o usuário mexeu em algum dado depois de
  abrir), o Esc pergunta se quer sair sem salvar (`vigiar_verificacao`).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox, QDialog, QDockWidget, QLineEdit,
    QMessageBox, QWidget,
)

# comandos que não viram «último comando»: navegação, arquivo, desfazer e liga/desliga da interface (repetir com o
# botão direito trocaria a etapa, o tema ou a área de trabalho por acidente)
PREFIXOS_SEM_REPETIR = ("etapa.", "programa.", "projeto.", "janela.")
SEM_REPETIR = frozenset({"editar.desfazer", "editar.refazer", "editar.colar", "ver.tema", "ver.minimizar_ribbon",
                         "ver.area_maxima", "ver.plotagem", "ver.verificacao", "modelagem.capturas"})


def repetivel(id_comando: str) -> bool:
    return bool(id_comando) and id_comando not in SEM_REPETIR and not id_comando.startswith(PREFIXOS_SEM_REPETIR)


def _editando(widget: QWidget | None) -> bool:
    """O foco está editando uma célula de tabela ou lista: o Esc é dela (desfaz a digitação)."""
    while widget is not None:
        if isinstance(widget, QAbstractItemView) and widget.state() == QAbstractItemView.State.EditingState:
            return True
        widget = widget.parentWidget()
    return False


PERGUNTA_SAIR = "Sair da calculadora sem salvar o elemento em verificação?"


def vigiar_verificacao(janela: QWidget) -> QWidget:
    """Marca a calculadora como «em verificação» (`janela.em_verificacao`) no primeiro dado mexido pelo usuário depois
    de aberta: texto digitado, escolha em lista, valor de campo numérico ou botão de opção. O Esc então pergunta."""
    janela.em_verificacao = False

    def marcar(*_args) -> None:
        janela.em_verificacao = True
    for campo in janela.findChildren(QLineEdit):
        campo.textEdited.connect(marcar)
    for campo in janela.findChildren(QComboBox):
        campo.activated.connect(marcar)
    for campo in janela.findChildren(QAbstractSpinBox):
        if hasattr(campo, "valueChanged"):
            campo.valueChanged.connect(marcar)
    for botao in janela.findChildren(QAbstractButton):
        if botao.isCheckable():
            botao.clicked.connect(marcar)
    return janela


def pode_sair(janela: QWidget) -> bool:
    """Sem verificação em curso sai direto; com ela, pergunta (Sim sai sem salvar)."""
    if not getattr(janela, "em_verificacao", False):
        return True
    resposta = QMessageBox.question(janela, "Sair da calculadora", PERGUNTA_SAIR,
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                    QMessageBox.StandardButton.No)
    return resposta == QMessageBox.StandardButton.Yes


class FiltroEsc(QObject):
    """Filtro de eventos da aplicação para o Esc (instalado pela janela principal)."""

    def __init__(self, principal) -> None:
        super().__init__(principal)
        self.principal = principal

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
        if evento.type() != QEvent.Type.KeyPress or evento.key() != Qt.Key.Key_Escape:
            return False
        if not isinstance(objeto, QWidget):
            return False
        janela = objeto.window()
        if janela is None or janela.windowType() == Qt.WindowType.Popup or _editando(QApplication.focusWidget()):
            return False
        if janela is self.principal:
            return self.principal.cancelar_com_esc(objeto)
        if hasattr(janela, "em_verificacao"):             # calculadora: pergunta com elemento em verificação
            if pode_sair(janela):
                janela.em_verificacao = False
                janela.close()
            return True
        # o próprio QDialog fecha com o Esc (reject); painel solto (dock flutuante) não fecha; outra janela principal
        # (testes) cuida do seu Esc
        if isinstance(janela, (QDialog, QDockWidget, type(self.principal))):
            return False
        janela.close()
        return True
