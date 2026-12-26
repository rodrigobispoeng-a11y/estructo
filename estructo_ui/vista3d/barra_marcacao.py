"""Barra de marcação da janela 3D, como a do Trimble Connect (thread «Visualizador 3D», 27/11/2026): no lugar da barra
do alto enquanto se marca, com a ferramenta (nuvem, seta, linha, texto, desenho), a cor, desfazer, apagar, a captura
que vira anotação na aba BIM/Compatibilização e «Concluída».
"""
from __future__ import annotations

import datetime

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QMenu, QPlainTextEdit,
                               QToolBar, QToolButton, QWidget)

from estructo.modelo.anotacoes import (CATEGORIAS_ANOTACAO, COR_MARCACAO, DESCRICAO_DISCIPLINA, DISCIPLINAS,
                                       Anotacao)
from estructo_ui.tema.qt import icone

FERRAMENTAS = (("Nuvem", "nuvem", "Nuvem de revisão: arraste em volta do que precisa de atenção"),
               ("Seta", "seta_marcacao", "Seta: arraste do início até o ponto indicado"),
               ("Linha", "linha", "Linha: arraste do início ao fim"),
               ("Texto", "texto", "Texto com chamada: arraste do ponto indicado até onde fica o texto"),
               ("Desenho", "desenho_livre", "Desenho livre: arraste o traço"))
# magenta da medição primeiro (o das marcações do Trimble), depois cores fortes que aparecem sobre o concreto
CORES_MARCACAO = (("Magenta", COR_MARCACAO), ("Vermelho", "#E53935"), ("Laranja", "#FB8C00"),
                  ("Amarelo", "#FDD835"), ("Verde", "#43A047"), ("Azul", "#1E88E5"), ("Preto", "#212121"))
INTERNA = "Anotação interna"


def _amostra(cor: str) -> QIcon:
    px = QPixmap(16, 16)
    px.fill(QColor(cor))
    return QIcon(px)


class BarraMarcacao(QToolBar):
    """Ferramenta, cor, desfazer, apagar, capturar e concluir; fala com a Vista3D da janela."""

    capturar = Signal()
    concluida = Signal()

    def __init__(self, vista, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.vista = vista
        self.setObjectName("tc_barra_marcacao")
        self.setIconSize(QSize(20, 20))
        self.setMovable(False)
        espaco = QWidget()
        from PySide6.QtWidgets import QSizePolicy
        espaco.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.addWidget(espaco)

        menu = QMenu(self)
        grupo = QActionGroup(menu)
        self.acoes: dict[str, QAction] = {}
        for tipo, nome_icone, dica in FERRAMENTAS:
            a = menu.addAction(icone(nome_icone), tipo)
            a.setObjectName(f"tc_marcacao_{tipo.lower()}")
            a.setToolTip(dica)
            a.setCheckable(True)
            a.triggered.connect(lambda _c=False, t=tipo: self.escolher(t))
            grupo.addAction(a)
            self.acoes[tipo] = a
        menu.setToolTipsVisible(True)
        self.ferramenta = QToolButton(self)
        self.ferramenta.setObjectName("tc_marcacao_ferramenta")
        self.ferramenta.setToolTip("Ferramenta de marcação (o arrasto com o botão esquerdo desenha; o clique numa "
                                   "marcação escolhe: arraste para mover, grips mudam os pontos, Delete apaga; "
                                   "duplo clique no texto edita; Esc conclui)")
        self.ferramenta.setMenu(menu)
        self.ferramenta.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.ferramenta.setAutoRaise(True)
        self.addWidget(self.ferramenta)

        menu_cor = QMenu(self)
        for nome, cor in CORES_MARCACAO:
            a = menu_cor.addAction(_amostra(cor), nome)
            a.triggered.connect(lambda _c=False, c=cor: self.definir_cor(c))
        self.cor = QToolButton(self)
        self.cor.setObjectName("tc_marcacao_cor")
        self.cor.setToolTip("Cor da marcação")
        self.cor.setMenu(menu_cor)
        self.cor.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.cor.setAutoRaise(True)
        self.addWidget(self.cor)
        self.addSeparator()

        def botao(chave, nome_icone, dica, acao):
            b = QToolButton(self)
            b.setObjectName(f"tc_marcacao_{chave}")
            b.setIcon(icone(nome_icone))
            b.setToolTip(dica)
            b.setAutoRaise(True)
            b.clicked.connect(acao)
            self.addWidget(b)
            return b
        botao("desfazer", "desfazer", "Desfazer a última mudança das marcações (Ctrl+Z)", vista.desfazer_marcacao)
        botao("capturar", "capturar_vista", "Capturar a vista com as marcações e criar a anotação (aba BIM / "
              "Compatibilização; entra no relatório)", self.capturar.emit)
        botao("apagar", "apagar", "Apagar todas as marcações desta vista", vista.limpar_marcacoes)
        self.addSeparator()
        fim = QToolButton(self)
        fim.setObjectName("tc_marcacao_concluida")
        fim.setText("Concluída")
        fim.setToolTip("Sai da marcação (as marcações ficam na vista até apagar ou criar a anotação)")
        fim.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        fim.setAutoRaise(True)
        fim.clicked.connect(self.concluida.emit)
        self.addWidget(fim)
        espaco2 = QWidget()
        espaco2.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.addWidget(espaco2)
        # Eng. Rodrigo, 01/12/2026: «ao clicar na tela automaticamente é inserida a nuvem de revisão ... clicar na
        # tela ativa o botão de seleção (função padrão)». A barra nasce escondida: só marca a Nuvem no botão, sem ligar
        # a marcação na vista (ela liga ao entrar em Marcação, `JanelaVista3D.marcar`)
        self.escolher("Nuvem", ligar=False)
        self.definir_cor(COR_MARCACAO)

    def escolher(self, tipo: str, ligar: bool = True) -> None:
        self.acoes[tipo].setChecked(True)
        self.ferramenta.setIcon(self.acoes[tipo].icon())
        if ligar:
            self.vista.definir_modo_marcacao(tipo)

    def definir_cor(self, cor: str) -> None:
        self.vista.cor_marcacao = cor
        self.cor.setIcon(_amostra(cor))


class DialogoNovaAnotacao(QDialog):
    """Título, área (interna ou compatibilização de uma disciplina), categoria e descrição da anotação capturada."""

    def __init__(self, autor: str = "", disciplina: str = DISCIPLINAS[0], pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoNovaAnotacao")
        self.setWindowTitle("Nova anotação da vista 3D")
        forma = QFormLayout(self)
        self.titulo = QLineEdit()
        self.titulo.setObjectName("nova_anotacao_titulo")
        self.titulo.setPlaceholderText("Ex.: conferir viga sobre a escada")
        forma.addRow("Título", self.titulo)
        self.area = QComboBox()
        self.area.setObjectName("nova_anotacao_area")
        self.area.addItem(INTERNA, "")
        for d in DISCIPLINAS:
            self.area.addItem(f"Compatibilização {d} ({DESCRICAO_DISCIPLINA[d]})", d)
        self.area.setCurrentIndex(max(0, self.area.findData(disciplina)))
        forma.addRow("Área", self.area)
        self.categoria = QComboBox()
        self.categoria.addItems(CATEGORIAS_ANOTACAO)
        forma.addRow("Categoria", self.categoria)
        self.descricao = QPlainTextEdit()
        self.descricao.setFixedHeight(80)
        forma.addRow("Descrição", self.descricao)
        self.autor = autor
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.accepted.connect(self._aceitar)
        botoes.rejected.connect(self.reject)
        forma.addRow(botoes)

    def _aceitar(self) -> None:
        if not self.titulo.text().strip():
            self.titulo.setFocus()
            return
        self.accept()

    def anotacao(self, marcacoes, camera: dict, elemento: str = "") -> Anotacao:
        return Anotacao(titulo=self.titulo.text().strip(), descricao=self.descricao.toPlainText().strip(),
                        categoria=self.categoria.currentText(), autor=self.autor,
                        data=datetime.date.today().strftime("%d/%m/%Y"), origem="Vista 3D",
                        disciplina=self.area.currentData() or "", elemento=elemento,
                        marcacoes=list(marcacoes), camera=dict(camera))
