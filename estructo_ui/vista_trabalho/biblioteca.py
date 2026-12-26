"""Biblioteca de ligações por categoria na vista de trabalho, como o cofre de ligações do Advance Steel (MET.38, pedido do Eng. Rodrigo de 26/12/2026).

Escolhida a figura, a linha de comando pede os perfis um a um, na ordem dos números dela, recusa o que não serve ao passo e o último clique cria. Os
modelos e os passos são de `aplicacoes.catalogo_ligacoes`; a ligação se monta e se muda como as outras macros.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import QAbstractItemView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.modelo import ligacoes_modelo as lgm
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

FIGURAS = Path(__file__).resolve().parents[1] / "tema" / "ligacoes"
LARGURA, ALTURA = 116, 84                    # da figura no cartão
PAPEL = Qt.ItemDataRole.UserRole
SO_CALCULADORA = "Ainda sem peças no 3D: abre a calculadora"


@lru_cache(maxsize=None)
def _figura(ident: str, vezes: float) -> QPixmap:
    """No tamanho do cartão, com os pontos da tela (`vezes`: a escala do Windows)."""
    q = QPixmap(str(FIGURAS / f"{ident}.png")).scaled(QSize(round(LARGURA * vezes), round(ALTURA * vezes)), mode=Qt.TransformationMode.SmoothTransformation)
    q.setDevicePixelRatio(vezes)
    return q


class _Cartao(QStyledItemDelegate):
    """A figura sobre branco, nos dois temas, e o nome embaixo em até três linhas."""

    def sizeHint(self, opcao, _indice) -> QSize:  # noqa: N802
        return QSize(LARGURA + 10, ALTURA + 14 + 3 * opcao.fontMetrics.height())

    def paint(self, p, opcao, indice) -> None:
        m = ct.POR_ID[indice.data(PAPEL)]
        escolhido, sob = opcao.state & QStyle.StateFlag.State_Selected, opcao.state & QStyle.StateFlag.State_MouseOver
        r = QRectF(opcao.rect).adjusted(1.5, 1.5, -1.5, -1.5)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(CORES.petroleo if escolhido else CORES.borda))
        p.setBrush(QColor(CORES.selecao_lista if escolhido else CORES.hover_botao if sob else CORES.fundo_campo))
        p.drawRoundedRect(r, 3, 3)
        figura = QRectF(r.center().x() - LARGURA / 2, r.top() + 3, LARGURA, ALTURA)
        recorte = QPainterPath()
        recorte.addRoundedRect(figura, 2, 2)
        p.save()
        p.setClipPath(recorte)
        p.fillRect(figura, Qt.GlobalColor.white)
        p.drawPixmap(figura.topLeft(), _figura(m.id, p.device().devicePixelRatioF()))
        if not m.tipo:
            fm = opcao.fontMetrics
            faixa = QRectF(figura.left(), figura.bottom() - fm.height() - 2, figura.width(), fm.height() + 2)
            p.fillRect(faixa, QColor(CORES.ambar_fundo))
            p.setPen(QColor(CORES.texto))
            p.drawText(faixa, Qt.AlignmentFlag.AlignCenter, "Só na calculadora")
        p.restore()
        p.setPen(QColor(CORES.selecao_lista_texto if escolhido else CORES.texto))
        p.drawText(QRectF(r.left() + 3, figura.bottom() + 3, r.width() - 6, r.bottom() - figura.bottom() - 4),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, m.nome)
        p.restore()


class BibliotecaLigacoes(QWidget):
    """A procura, as categorias e os cartões."""
    escolhido = Signal(str)                                  # o id do modelo

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.procura = QLineEdit(placeholderText="Procurar ligação", clearButtonEnabled=True)
        self.procura.textChanged.connect(self._listar)
        self.categorias = QListWidget()
        self.categorias.setIconSize(QSize(20, 20))
        for nome, desenho in ct.CATEGORIAS.items():
            quantos = sum(m.categoria == nome for m in ct.MODELOS)
            item = QListWidgetItem(icone(desenho), f"{nome} ({quantos})")
            item.setData(PAPEL, nome)
            self.categorias.addItem(item)
        self.categorias.setFixedHeight(self.categorias.sizeHintForRow(0) * len(ct.CATEGORIAS) + 6)
        self.categorias.setCurrentRow(0)
        self.categorias.itemClicked.connect(lambda _i: self.procura.clear() if self.procura.text() else self._listar())
        self.categorias.currentRowChanged.connect(lambda _k: self._listar())
        self.cartoes = QListWidget()
        self.cartoes.setViewMode(QListWidget.ViewMode.IconMode)
        self.cartoes.setMovement(QListWidget.Movement.Static)
        self.cartoes.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.cartoes.setUniformItemSizes(True)
        self.cartoes.setSpacing(1)
        self.cartoes.setMouseTracking(True)
        self.cartoes.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.cartoes.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.cartoes.setItemDelegate(_Cartao(self.cartoes))
        self.cartoes.itemClicked.connect(lambda item: self.escolhido.emit(item.data(PAPEL)))
        self.vazio = QLabel("Nenhuma ligação com este nome.", wordWrap=True)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(6, 6, 6, 6)
        coluna.addWidget(self.procura)
        coluna.addWidget(self.categorias)
        coluna.addWidget(self.vazio)
        coluna.addWidget(self.cartoes, 1)
        self._marcado = ""
        self._listar()

    def categoria(self) -> str:
        return self.categorias.currentItem().data(PAPEL)

    def mostrados(self) -> list[str]:
        return [self.cartoes.item(k).data(PAPEL) for k in range(self.cartoes.count())]

    def _listar(self, *_a) -> None:
        """Com texto na procura, os de todas as categorias."""
        texto = self.procura.text().strip()
        modelos = ct.procurar(texto) if texto else [m for m in ct.MODELOS if m.categoria == self.categoria()]
        self.cartoes.clear()
        for m in modelos:
            item = QListWidgetItem(m.nome)
            item.setData(PAPEL, m.id)
            item.setToolTip(f"{m.nome}\n{ct.ordem(m) if m.tipo else SO_CALCULADORA + '.'}")
            self.cartoes.addItem(item)
        self.vazio.setVisible(not modelos)
        self.marcar(self._marcado)
        if texto:
            self.categorias.clearSelection()
        else:
            self.categorias.currentItem().setSelected(True)

    def marcar(self, ident: str) -> None:
        """O cartão da ligação em curso; vazio tira a marca."""
        self._marcado = ident
        self.cartoes.clearSelection()
        for k in range(self.cartoes.count()):
            if self.cartoes.item(k).data(PAPEL) == ident:
                self.cartoes.item(k).setSelected(True)

    def ir_para(self, ident: str) -> None:
        """Mostra a categoria do modelo e o cartão dele."""
        if ident not in self.mostrados():
            self.procura.clear()
            self.categorias.setCurrentRow(list(ct.CATEGORIAS).index(ct.POR_ID[ident].categoria))
        self.marcar(ident)
        self.cartoes.scrollToItem(self.cartoes.item(self.mostrados().index(ident)))


class ModoBiblioteca:
    """A parte da janela da vista de trabalho que conduz os cliques do modelo escolhido na biblioteca."""

    def _montar_biblioteca(self) -> None:
        self.modelo: ct.Modelo | None = None
        self.recusado = ""                                       # por que a última peça clicada não entrou, à frente da instrução
        self.biblioteca = BibliotecaLigacoes()
        self.biblioteca.escolhido.connect(self.usar)

    def abrir_biblioteca(self) -> None:
        self.abas.setCurrentWidget(self.biblioteca)
        self.biblioteca.procura.setFocus()

    def _usar_modelo(self, ident: str) -> None:
        m = ct.POR_ID[ident]
        if not m.tipo:
            self.biblioteca.marcar("")
            self.usar("selecionar")
            self.calculadoraPedida.emit(m.calculadora)
            return
        if m.tipo == lgm.ENRIJECEDORES and not self.em_3d:       # vai no ponto clicado, que só o 3D dá (MET.36b)
            self.abrir_3d()
        self.selecao = frozenset()                               # a ordem é a dos cliques
        self._usar_ligacao(m.tipo, modelo=m)
        self.biblioteca.ir_para(ident)

    def _clique_do_modelo(self, ident: str) -> None:
        """Um passo: a peça errada não entra, e o último clique cria."""
        m, k = self.modelo, len(self.ordem)
        self.recusado = ""
        self.statusBar().clearMessage()
        if ident not in self.ordem and self._que_ligam({ident}) and k < len(m.passos) and (motivo := ct.recusa(self.edificio, m.passos[k], ident)):
            self.recusado = f"{motivo}."
            self._atualizar_ligacao()
            return
        if not self._por_no_ponto(ident):
            self._pecas_da_ligacao({ident}, True)
        if m.mais or len(self.ordem) != len(m.passos) or len(self.ordem) < k or ident not in self.ordem:
            return
        if self.painel_ligacao.botao_aplicar.isEnabled():
            if self.aplicar_ligacao() and self.ligacao is not None:
                self.avisar(f"{self.ligacao.nome} criada. Enter repete «{m.nome}».")
            return
        self.recusado = self.painel_ligacao.resumo.text() or "Estas peças não formam esta ligação."
        self.definir_selecao(self.selecao - {ident})             # o passo se repete com outra peça
        self._por_na_ordem()
        self._atualizar_ligacao()
