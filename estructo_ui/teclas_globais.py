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

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox, QDialog, QDockWidget, QLineEdit,
    QMessageBox, QWidget,
)

# comandos que não viram «último comando»: navegação, arquivo, desfazer e liga/desliga da interface (repetir com o
# botão direito trocaria a etapa, o tema ou a área de trabalho por acidente)
PREFIXOS_SEM_REPETIR = ("etapa.", "programa.", "projeto.", "janela.", "ver.exibicao_")
SEM_REPETIR = frozenset({"editar.desfazer", "editar.refazer", "editar.colar", "ver.tema", "ver.minimizar_ribbon",
                         "ver.area_maxima", "ver.plotagem", "ver.verificacao", "modelagem.capturas"})


def repetivel(id_comando: str) -> bool:
    return bool(id_comando) and id_comando not in SEM_REPETIR and not id_comando.startswith(PREFIXOS_SEM_REPETIR)


def _editando(widget: QWidget | None) -> bool:
    """O foco está editando uma célula de tabela ou lista, ou um campo que larga a digitação com o Esc (`esc_proprio`): o Esc é dele."""
    if getattr(widget, "esc_proprio", False):
        return True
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
        if getattr(objeto, "esc_proprio", False):
            return False                                      # a tecla já chegou ao campo que trata o próprio Esc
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
        vistas = _vistas_3d(janela)
        if vistas:
            # Eng. Rodrigo, 11/12/2026: «dentro do visualizador 3D, clicar em Esc não fecha o 3D. Fechar deve ser a
            # partir da janela». Os comandos do 3D (medir, marcar, caixa livre, volumetria) têm Esc próprio, que chega
            # antes deste filtro; aqui o Esc só solta a seleção e volta ao Selecionar, e a janela fica aberta.
            for vista in vistas:
                if vista.cena.selecao:
                    vista.selecionar(())
            return True
        janela.close()
        return True


def _vistas_3d(janela: QWidget) -> list:
    """As vistas 3D da janela (janela 3D única, ferros em 3D, modelo analítico, 3D destacado do navegador)."""
    from estructo_ui.vista3d.widget import Vista3D
    if isinstance(janela, Vista3D):
        return [janela]
    return janela.findChildren(Vista3D)


# IU.F21 (06/12/2026, rodada da vigia): o `FiltroEsc` instalado de vez na aplicação recebe em Python TODO evento de
# todo widget (desenho, polimento, filhos...): abrir uma janela ficava 25 a 40 % mais lento (Central de critérios 0,79 →
# 1,03 s; troca de tema 5,0 → 8,2 s). Agora a aplicação só passa pelo filtro enquanto um Esc está sendo entregue: as
# janelas do sistema (QWindow, poucos eventos) avisam quando o Esc chega, o filtro entra na aplicação, o Qt entrega a
# tecla do mesmo jeito de antes (mesmo widget, mesma propagação) e o filtro sai no ciclo seguinte.
ARMAR_SEMPRE = False           # testes que mandam a tecla direto ao widget (sem passar pela QWindow) ligam o modo antigo


class ArmadorEsc(QObject):
    """Vigia as janelas do sistema e instala o `FiltroEsc` na aplicação só durante a entrega de um Esc."""

    def __init__(self, filtro: FiltroEsc) -> None:
        super().__init__(filtro)
        self.filtro = filtro
        self.armado = False
        app = QApplication.instance()
        if ARMAR_SEMPRE:
            app.installEventFilter(filtro)
            self.armado = True
            return
        QGuiApplication.instance().focusWindowChanged.connect(self.vigiar)
        self.vigiar(QGuiApplication.focusWindow())

    def vigiar(self, janela) -> None:
        if janela is not None:
            janela.installEventFilter(self)          # instalar de novo não duplica (o Qt só move o filtro à frente)

    def eventFilter(self, objeto, evento) -> bool:  # noqa: N802 (nome do Qt)
        if evento.type() == QEvent.Type.KeyPress and evento.key() == Qt.Key.Key_Escape:
            self.armar()
        return False

    def armar(self) -> None:
        if self.armado:
            return
        QApplication.instance().installEventFilter(self.filtro)
        self.armado = True
        QTimer.singleShot(0, self.desarmar)

    def desarmar(self) -> None:
        if self.armado and not ARMAR_SEMPRE:
            QApplication.instance().removeEventFilter(self.filtro)
            self.armado = False


def instalar(principal) -> FiltroEsc:
    """O `FiltroEsc` da janela principal, armado pelas janelas do sistema (IU.F21)."""
    filtro = FiltroEsc(principal)
    filtro.armador = ArmadorEsc(filtro)
    return filtro
