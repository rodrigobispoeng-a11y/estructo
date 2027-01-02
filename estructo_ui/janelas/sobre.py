"""Arquivo › Sobre o Estructo (14/11/2026): versão do programa, data e commit da atualização, formato do arquivo de
projeto e as novidades (uma linha por atualização publicada, com o número do PR). A versão vem de `estructo.versao`."""
from __future__ import annotations

import platform

import PySide6
from PySide6.QtCore import Qt, qVersion
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import versao
from estructo.modelo import arquivo as arquivo_projeto
from estructo_ui.janelas.manual import montar_menu
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

COLUNAS = ("Data", "Atualização", "PR")


class JanelaSobre(QDialog):
    """`abrir_manual(capitulo, pdf=…)`: abre o manual (MA.1); sem ele, o menu do manual não aparece."""

    def __init__(self, pai: QWidget | None = None, atual: versao.Versao | None = None,
                 novidades: list[versao.Novidade] | None = None, desde: str = "", abrir_manual=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaSobre")
        self.setWindowTitle("Sobre o Estructo")
        self.resize(760, 560)
        atual = atual or versao.atual()
        novidades = versao.novidades() if novidades is None else novidades
        coluna = QVBoxLayout(self)
        titulo = QLabel(f"ESTRUCTO {atual.numero}")
        titulo.setObjectName("tituloSobre")
        pintar(titulo, lambda: f"font-size:18pt; font-weight:600; color:{CORES.petroleo};")
        topo = QHBoxLayout()
        topo.addWidget(titulo, 1)
        self.botao_manual = QPushButton(icone("manual"), "Manual do Estructo")
        self.botao_manual.setObjectName("sobreManual")
        self.botao_manual.setVisible(abrir_manual is not None)
        if abrir_manual is not None:
            self.menu_manual = montar_menu(QMenu(self.botao_manual), lambda chave: self._manual(abrir_manual, chave),
                                           lambda: self._manual(abrir_manual, "", pdf=True))
            self.botao_manual.setMenu(self.menu_manual)
        topo.addWidget(self.botao_manual)
        coluna.addLayout(topo)
        form = QFormLayout()
        self.rotulo_versao = QLabel(atual.numero)
        self.rotulo_versao.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Versão", self.rotulo_versao)
        form.addRow("Atualização de", QLabel(atual.data_curta or "—"))
        commit = QLabel(atual.commit or "—")
        commit.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow("Commit", commit)
        situacao = ("publicada (main)" if atual.publicada else
                    "em desenvolvimento (fora da main)" if atual.commit else "sem git: versão desconhecida")
        form.addRow("Situação", QLabel(situacao))
        form.addRow("Arquivo de projeto", QLabel(f"{arquivo_projeto.EXTENSAO}, esquema {arquivo_projeto.VERSAO_ESQUEMA}"))
        form.addRow("Ambiente", QLabel(f"Python {platform.python_version()} · Qt {qVersion()} · "
                                        f"PySide6 {PySide6.__version__}"))
        coluna.addLayout(form)
        explicacao = QLabel(f"O número sobe a cada atualização publicada ({versao.SERIE}.N, com N contando as "
                            "atualizações desde o início). Os projetos salvos guardam a versão que os gravou.")
        explicacao.setWordWrap(True)
        pintar(explicacao, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(explicacao)
        cabecalho = QLabel(f"Novidades desde a {desde}" if desde else "Novidades (últimas atualizações)")
        cabecalho.setStyleSheet("font-weight:600; margin-top:6px;")
        coluna.addWidget(cabecalho)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaNovidades")
        self.lista.setHeaderLabels(COLUNAS)
        self.lista.setRootIsDecorated(False)
        self.lista.setAlternatingRowColors(True)
        for n in novidades:
            item = QTreeWidgetItem([n.data_curta, n.titulo, f"#{n.pr}" if n.pr else ""])
            item.setToolTip(1, f"{n.titulo}\ncommit {n.commit}")
            self.lista.addTopLevelItem(item)
        if not novidades:
            self.lista.addTopLevelItem(QTreeWidgetItem(["", "Histórico indisponível (sem git)", ""]))
        cab = self.lista.header()
        cab.setStretchLastSection(False)
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        cab.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        coluna.addWidget(self.lista, 1)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        botoes.button(QDialogButtonBox.StandardButton.Close).setText("Fechar")
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)

    def _manual(self, abrir, chave: str, *, pdf: bool = False) -> None:
        """Fecha o Sobre (que trava a janela principal) e abre o manual."""
        self.accept()
        abrir(chave, pdf=pdf)
