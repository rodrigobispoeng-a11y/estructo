"""Esc e repetir comando no programa todo (pedidos do Eng. Rodrigo, 22/11/2026 20h25 Cuiabá).

- «Depois de usar um comando e concluir, clicar com o direito do mouse ou Enter repete esse último comando, inclusive
  reabre janelas de diálogo, se essa foi a última ação»: todo comando executado pelo registro (ribbon, atalho, busca,
  linha de comando) passa a ser o último comando (`repetivel`), não só os de desenho na planta (PLA-50).
- «O botão Esc cancela, inclusive fecha janelas de diálogo»: `FiltroEsc` fecha a janela solta (resultados, faixas,
  calculadoras, 3D) que estiver ativa e, na janela principal com o foco fora da planta, cancela o comando em curso. As
  caixas de diálogo (QDialog) já fecham com o Esc sem gravar; os editores de desenho que perguntam antes de descartar
  um desenho editado continuam perguntando (proteção do trabalho, D-511).
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractItemView, QApplication, QDialog, QDockWidget, QWidget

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
        # o próprio QDialog fecha com o Esc (reject); painel solto (dock flutuante) não fecha; outra janela principal
        # (testes) cuida do seu Esc
        if isinstance(janela, (QDialog, QDockWidget, type(self.principal))):
            return False
        janela.close()
        return True
