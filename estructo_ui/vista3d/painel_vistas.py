"""Painel «Vistas» da janela 3D (pedido do Eng. Rodrigo de 28/11/2026, como as vistas do Trimble Connect).

Cada vista salva aparece com a miniatura, o nome e quem salvou; o clique volta a ela (câmera, corte, visibilidade,
IFC das disciplinas e marcações), dois cliques renomeiam. A barra do painel salva a vista atual, atualiza a escolhida
com a vista atual, renomeia, muda a ordem e exclui (com confirmação).
"""
from __future__ import annotations

import base64
import weakref

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PySide6.QtGui import QAction, QIcon, QImage, QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QListWidget, QListWidgetItem, QToolBar, QVBoxLayout

from estructo_ui.tema.qt import icone

TAMANHO_MINIATURA = QSize(176, 110)


def miniatura_png(imagem: QImage, tamanho: QSize = TAMANHO_MINIATURA) -> str:
    """A imagem da vista reduzida e recortada no centro (proporção do cartão), em PNG base64."""
    if imagem is None or imagem.isNull():
        return ""
    reduzida = imagem.scaled(tamanho, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                             Qt.TransformationMode.SmoothTransformation)
    x = (reduzida.width() - tamanho.width()) // 2
    y = (reduzida.height() - tamanho.height()) // 2
    recorte = reduzida.copy(x, y, tamanho.width(), tamanho.height())
    dados = QByteArray()
    buffer = QBuffer(dados)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    recorte.save(buffer, "PNG")
    buffer.close()
    return base64.b64encode(bytes(dados)).decode("ascii")


def pixmap_da_miniatura(texto: str) -> QPixmap:
    pm = QPixmap()
    if texto:
        try:
            pm.loadFromData(base64.b64decode(texto), "PNG")
        except (ValueError, TypeError):
            pm = QPixmap()
    if pm.isNull():
        pm = QPixmap(TAMANHO_MINIATURA)
        pm.fill(Qt.GlobalColor.lightGray)
    return pm


class PainelVistas(QFrame):
    ID = Qt.ItemDataRole.UserRole

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.setObjectName("tc_painel_vistas")
        self._ref_janela = weakref.ref(janela)
        col = QVBoxLayout(self)
        col.setContentsMargins(12, 10, 6, 6)
        titulo = QLabel("Vistas")
        titulo.setObjectName("tc_titulo_painel")
        col.addWidget(titulo)
        sub = QLabel("Vistas salvas deste edifício: câmera, corte, visibilidade, IFC e marcações")
        sub.setObjectName("tc_subtitulo_painel")
        sub.setWordWrap(True)
        col.addWidget(sub)
        self.ferramentas = QToolBar()
        self.ferramentas.setObjectName("tc_ferramentas_vistas")
        self.ferramentas.setIconSize(QSize(18, 18))
        self.acoes: dict[str, QAction] = {}
        for chave, nome_icone, rotulo, dica, funcao in (
                ("salvar", "vista_salvar", "Salvar vista", "Salva a vista atual (câmera, corte, visibilidade, IFC das "
                 "disciplinas e marcações) com um nome novo", lambda: self.janela.salvar_vista()),
                ("atualizar", "vista_atualizar", "Atualizar com a vista atual", "Troca o que a vista escolhida guarda "
                 "pela vista como está agora, mantendo o nome", lambda: self._no_escolhido(self.janela.atualizar_vista)),
                ("renomear", "renomear_ifc", "Renomear", "Troca o nome da vista escolhida (dois cliques também)",
                 lambda: self._no_escolhido(self.janela.pedir_renomear_vista)),
                ("subir", "seta_cima", "Subir", "Sobe a vista escolhida na lista",
                 lambda: self._no_escolhido(lambda i: self.janela.mover_vista(i, -1))),
                ("descer", "seta_baixo", "Descer", "Desce a vista escolhida na lista",
                 lambda: self._no_escolhido(lambda i: self.janela.mover_vista(i, 1))),
                ("excluir", "apagar", "Excluir", "Exclui a vista escolhida (pede confirmação)",
                 lambda: self._no_escolhido(self.janela.pedir_excluir_vista))):
            a = self.ferramentas.addAction(icone(nome_icone), rotulo)
            a.setObjectName(f"tc_vista_{chave}")
            a.setToolTip(f"{rotulo}: {dica}")
            a.triggered.connect(funcao)
            self.acoes[chave] = a
        col.addWidget(self.ferramentas)
        self.lista = QListWidget()
        self.lista.setObjectName("tc_lista_vistas")
        self.lista.setIconSize(TAMANHO_MINIATURA * 0.6)
        self.lista.setSpacing(3)
        self.lista.setFrameShape(QFrame.Shape.NoFrame)
        self.lista.setWordWrap(True)
        self.lista.itemClicked.connect(lambda item: self.janela.aplicar_vista(item.data(self.ID)))
        self.lista.itemDoubleClicked.connect(lambda item: self.janela.pedir_renomear_vista(item.data(self.ID)))
        self.lista.currentItemChanged.connect(lambda *_: self._atualizar_botoes())
        col.addWidget(self.lista, 1)
        self.vazio = QLabel("Nenhuma vista salva. Ajuste a câmera, o corte e o que aparece e clique em «Salvar vista».")
        self.vazio.setObjectName("tc_subtitulo_painel")
        self.vazio.setWordWrap(True)
        col.addWidget(self.vazio)
        self.montar()

    @property
    def janela(self):
        return self._ref_janela()

    def escolhido(self) -> str | None:
        item = self.lista.currentItem()
        return item.data(self.ID) if item is not None else None

    def _no_escolhido(self, funcao) -> None:
        if self.escolhido():
            funcao(self.escolhido())

    def _atualizar_botoes(self) -> None:
        k = self.lista.currentRow()
        tem = self.escolhido() is not None
        for chave in ("atualizar", "renomear", "excluir"):
            self.acoes[chave].setEnabled(tem)
        self.acoes["subir"].setEnabled(tem and k > 0)
        self.acoes["descer"].setEnabled(tem and k < self.lista.count() - 1)

    def montar(self, escolher: str | None = None) -> None:
        escolher = escolher or self.escolhido()
        self.lista.blockSignals(True)
        self.lista.clear()
        for v in self.janela.vistas_salvas:
            detalhe = " · ".join(x for x in (v.autor, v.data) if x)
            item = QListWidgetItem(QIcon(pixmap_da_miniatura(v.miniatura)), f"{v.nome}\n{detalhe}" if detalhe else v.nome)
            item.setData(self.ID, v.id)
            item.setToolTip(f"{v.nome}\nClique: volta a esta vista. Dois cliques: renomear")
            self.lista.addItem(item)
            if v.id == escolher:
                self.lista.setCurrentItem(item)
        self.lista.blockSignals(False)
        self.vazio.setVisible(not self.janela.vistas_salvas)
        self._atualizar_botoes()
