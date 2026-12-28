"""Biblioteca de ligações e escadas por categoria na vista de trabalho, como o cofre de ligações do Advance Steel (MET.38, pedido do Eng. Rodrigo de 26/12/2026).

Escolhida a figura, a linha de comando pede os perfis um a um, na ordem dos números dela, recusa o que não serve ao passo e o último clique cria. Os
modelos e os passos são de `aplicacoes.catalogo_ligacoes`; a ligação se monta e se muda como as outras macros. As favoritas e os padrões do usuário
(MET.38c) vêm de `padroes_ligacao_tela`. A escada (AS.11b) pede pontos, na planta ou numa vista de lado, e se cria como as outras macros da estrutura; o
guarda-corpo (AS.11b3) pede as peças em que se apoia, e o Enter o cria.
"""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QBuffer, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QAbstractItemView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QStyle, QStyledItemDelegate, QVBoxLayout, QWidget

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.aplicacoes import padroes_de_ligacao as pl
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_modelo as lgm
from estructo.unidades import formatar_numero
from estructo_ui.padroes_ligacao_tela import PadroesDeLigacao
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone
from estructo_ui.vista_trabalho.salvar_padrao import JanelaPadrao

FIGURAS = Path(__file__).resolve().parents[1] / "tema" / "ligacoes"
LARGURA, ALTURA = 116, 84                    # da figura no cartão
MARCA = 20                                   # o quadrado da estrela, no canto do cartão
PAPEL = Qt.ItemDataRole.UserRole
SO_CALCULADORA = "Ainda sem peças no 3D: abre a calculadora"
FAVORITAS = "Favoritas"
SEM_FAVORITAS = "Nenhuma favorita ainda. Clique na estrela de um cartão para pô-la aqui."
_ESTRELA = ((0, -1), (0.26, -0.36), (0.95, -0.31), (0.42, 0.14), (0.59, 0.81), (0, 0.45), (-0.59, 0.81), (-0.42, 0.14), (-0.95, -0.31), (-0.26, -0.36))


@lru_cache(maxsize=256)
def _figura(ident: str, png: str, vezes: float) -> QPixmap:
    """No tamanho do cartão, com os pontos da tela (`vezes`: a escala do Windows). `png`: a do padrão do usuário, em base64."""
    q = QPixmap()
    if not (png and q.loadFromData(base64.b64decode(png))):
        q = QPixmap(str(FIGURAS / f"{ident}.png"))
    q = q.scaled(QSize(round(LARGURA * vezes), round(ALTURA * vezes)), mode=Qt.TransformationMode.SmoothTransformation)
    q.setDevicePixelRatio(vezes)
    return q


def figura_do_padrao(p: pl.Padrao) -> str:
    """A ligação com os valores do padrão, em PNG base64; vazia, se eles não cabem no exemplo da figura."""
    from dataclasses import replace

    from estructo_ui.vista_trabalho.figura_da_ligacao import desenhar
    try:
        imagem = desenhar(replace(ct.POR_ID[p.modelo], valores=p.valores))
    except (cm.ComandoRecusado, ValueError, IndexError):
        return ""
    dentro = QBuffer()
    dentro.open(QBuffer.OpenModeFlag.WriteOnly)
    imagem.save(dentro, "PNG")
    return base64.b64encode(bytes(dentro.data())).decode("ascii")


class _Cartao(QStyledItemDelegate):
    """A figura sobre branco, nos dois temas, com o código e a estrela nos cantos, e o nome embaixo em até três linhas."""

    def __init__(self, biblioteca) -> None:
        super().__init__(biblioteca.cartoes)
        self.b = biblioteca

    def sizeHint(self, opcao, _indice) -> QSize:  # noqa: N802
        return QSize(LARGURA + 10, ALTURA + 14 + 3 * opcao.fontMetrics.height())

    @staticmethod
    def estrela(r) -> QRectF:
        """Onde ela se clica, no cartão `r`."""
        return QRectF(r.right() - MARCA - 3, r.top() + 3, MARCA, MARCA)

    def paint(self, p, opcao, indice) -> None:
        m = self.b.por_id[indice.data(PAPEL)]
        escolhido, sob = opcao.state & QStyle.StateFlag.State_Selected, opcao.state & QStyle.StateFlag.State_MouseOver
        fm = opcao.fontMetrics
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
        padrao = self.b.do_usuario.get(m.id)
        p.drawPixmap(figura.topLeft(), _figura(padrao.modelo if padrao else m.id, padrao.figura if padrao else "", p.device().devicePixelRatioF()))
        faixa = QRectF(figura.left(), figura.bottom() - fm.height() - 2, figura.width(), fm.height() + 2)
        for vale, fundo, texto, letra in ((not m.tipo, CORES.ambar_fundo, "Só na calculadora", CORES.texto),
                                          (m.do_usuario, CORES.petroleo, "Meu padrão", "#FFFFFF")):
            if vale:
                p.fillRect(faixa, QColor(fundo))
                p.setPen(QColor(letra))
                p.drawText(faixa, Qt.AlignmentFlag.AlignCenter, texto)
        p.restore()
        # sobre a figura, que é branca nos dois temas
        negrito = opcao.font
        negrito.setBold(True)
        p.setFont(negrito)
        codigo = QRectF(figura.left(), figura.top(), p.fontMetrics().horizontalAdvance(m.codigo) + 8, fm.height() + 1)
        p.fillRect(codigo, QColor("#E6ECF2"))
        p.setPen(QColor("#1E2633"))
        p.drawText(codigo, Qt.AlignmentFlag.AlignCenter, m.codigo)
        favorita = m.id in self.b.favoritas
        if favorita or sob:
            c = self.estrela(opcao.rect).center()
            p.setPen(QPen(QColor("#B7791F"), 1.2))
            p.setBrush(QColor("#F2B233") if favorita else QColor("#FFFFFF"))
            p.drawPolygon(QPolygonF([c + QPointF(7 * x, 7 * y) for x, y in _ESTRELA]))
        p.setFont(opcao.widget.font() if opcao.widget is not None else opcao.font)
        p.setPen(QColor(CORES.selecao_lista_texto if escolhido else CORES.texto))
        p.drawText(QRectF(r.left() + 3, figura.bottom() + 3, r.width() - 6, r.bottom() - figura.bottom() - 4),
                   Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap, m.nome)
        p.restore()


class _Cartoes(QListWidget):
    """O clique na estrela põe e tira das favoritas, sem escolher a ligação."""
    estrelaClicada = Signal(str)

    def _na_estrela(self, ev):
        item = self.itemAt(ev.position().toPoint())
        na_estrela = item is not None and ev.button() == Qt.MouseButton.LeftButton and _Cartao.estrela(self.visualItemRect(item)).contains(ev.position())
        return item if na_estrela else None

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if (item := self._na_estrela(ev)) is not None:
            self.estrelaClicada.emit(item.data(PAPEL))
        elif ev.button() == Qt.MouseButton.LeftButton:       # o botão direito só abre o menu
            super().mousePressEvent(ev)

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        self.mousePressEvent(ev)


class LigacoesPorCategoria(QWidget):
    """A procura, as categorias e os cartões."""
    escolhido = Signal(str)                                  # o id do modelo
    editarPadrao = Signal(str)                               # os do usuário
    apagarPadrao = Signal(str)

    def __init__(self, padroes: PadroesDeLigacao, pai=None) -> None:
        super().__init__(pai)
        self.padroes = padroes
        self.por_id: dict[str, ct.Modelo] = {}
        self.do_usuario: dict[str, pl.Padrao] = {}
        self.favoritas: list[str] = []
        self.procura = QLineEdit(placeholderText="Procurar por código ou nome", clearButtonEnabled=True)
        self.procura.addAction(icone("pesquisar"), QLineEdit.ActionPosition.LeadingPosition)
        self.procura.setToolTip("Procura em todas as categorias. O Enter usa a primeira da lista.")
        self.procura.textChanged.connect(self._listar)
        self.procura.returnPressed.connect(self._usar_a_primeira)
        self.categorias = QListWidget()
        self.categorias.setIconSize(QSize(20, 20))
        for nome, desenho in {FAVORITAS: "favoritas", **ct.CATEGORIAS}.items():
            item = QListWidgetItem(icone(desenho), nome)
            item.setData(PAPEL, nome)
            self.categorias.addItem(item)
        self.categorias.setFixedHeight(self.categorias.sizeHintForRow(0) * self.categorias.count() + 6)
        self.cartoes = _Cartoes()
        self.cartoes.setViewMode(QListWidget.ViewMode.IconMode)
        self.cartoes.setMovement(QListWidget.Movement.Static)
        self.cartoes.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.cartoes.setUniformItemSizes(True)
        self.cartoes.setSpacing(1)
        self.cartoes.setMouseTracking(True)
        self.cartoes.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.cartoes.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.cartoes.setItemDelegate(_Cartao(self))
        self.cartoes.itemClicked.connect(lambda item: self.escolhido.emit(item.data(PAPEL)))
        self.cartoes.estrelaClicada.connect(lambda ident: self.padroes.favoritar(ident))
        self.cartoes.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.cartoes.customContextMenuRequested.connect(self._menu)
        self.vazio = QLabel(wordWrap=True)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(6, 6, 6, 6)
        coluna.addWidget(self.procura)
        coluna.addWidget(self.categorias)
        coluna.addWidget(self.vazio)
        coluna.addWidget(self.cartoes, 1)
        self._marcado = ""
        self.categorias.setCurrentRow(1)
        self.usar_padroes(padroes)
        self.categorias.itemClicked.connect(lambda _i: self.procura.clear() if self.procura.text() else self._listar())
        self.categorias.currentRowChanged.connect(lambda _k: self._listar())

    def usar_padroes(self, padroes: PadroesDeLigacao) -> None:
        """Os da janela principal, os mesmos em todas as vistas abertas. Quem tem favoritas começa nelas."""
        if self.por_id:
            self.padroes.mudou.disconnect(self._reler)
        self.padroes = padroes
        padroes.mudou.connect(self._reler)
        self._reler()
        if self.favoritas:
            self.abrir_categoria(FAVORITAS)

    def _reler(self) -> None:
        """O arquivo dos padrões pode ter mudado noutro computador."""
        self.do_usuario = {p.na_biblioteca: p for p in self.padroes.ler()}
        self.por_id = {m.id: m for m in (*self.padroes.modelos(), *ct.MODELOS)}         # os do usuário à frente, em cada categoria
        self.favoritas = [i for i in self.padroes.favoritas() if i in self.por_id]
        for k in range(self.categorias.count()):
            item = self.categorias.item(k)
            item.setText(f"{item.data(PAPEL)} ({len(self._da_categoria(item.data(PAPEL)))})")
        self._listar()

    def showEvent(self, ev) -> None:  # noqa: N802
        super().showEvent(ev)
        self._reler()

    def categoria(self) -> str:
        return self.categorias.currentItem().data(PAPEL)

    def abrir_categoria(self, nome: str) -> None:
        self.procura.clear()
        self.categorias.setCurrentRow([FAVORITAS, *ct.CATEGORIAS].index(nome))
        self._listar()

    def mostrados(self) -> list[str]:
        return [self.cartoes.item(k).data(PAPEL) for k in range(self.cartoes.count())]

    def _da_categoria(self, nome: str) -> list[ct.Modelo]:
        return [self.por_id[i] for i in self.favoritas] if nome == FAVORITAS else [m for m in self.por_id.values() if m.categoria == nome]

    def _listar(self, *_a) -> None:
        """Com texto na procura, os de todas as categorias."""
        texto = self.procura.text().strip()
        modelos = ct.procurar(texto, self.por_id.values()) if texto else self._da_categoria(self.categoria())
        onde = self.cartoes.verticalScrollBar().value() if [m.id for m in modelos] == self.mostrados() else 0
        self.cartoes.clear()
        for m in modelos:
            item = QListWidgetItem(m.nome)
            item.setData(PAPEL, m.id)
            item.setToolTip(f"{m.titulo}\n{ct.ordem(m) if m.tipo else SO_CALCULADORA + '.'}")
            self.cartoes.addItem(item)
        self.cartoes.verticalScrollBar().setValue(onde)
        falta = "" if modelos else "Nada na biblioteca com este código ou nome." if texto else SEM_FAVORITAS
        self.vazio.setText("\n".join(t for t in (self.padroes.problema, falta) if t))
        self.vazio.setVisible(bool(self.vazio.text()))
        self.marcar(self._marcado)
        if texto:
            self.categorias.clearSelection()
        else:
            self.categorias.currentItem().setSelected(True)

    def _usar_a_primeira(self) -> None:
        if self.procura.text().strip() and self.cartoes.count():
            self.escolhido.emit(self.mostrados()[0])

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
            self.abrir_categoria(self.por_id[ident].categoria)
        self.marcar(ident)
        self.cartoes.scrollToItem(self.cartoes.item(self.mostrados().index(ident)))

    # --- botão direito ------------------------------------------------------------------------------------------------
    def _menu(self, ponto) -> None:
        item = self.cartoes.itemAt(ponto)
        if item is not None:
            self.menu_de(item.data(PAPEL)).popup(self.cartoes.viewport().mapToGlobal(ponto))

    def menu_de(self, ident: str) -> QMenu:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        comandos = [("Tirar das favoritas" if ident in self.favoritas else "Pôr nas favoritas", self.padroes.favoritar)]
        if ident in self.do_usuario:
            comandos += [("Mudar nome e código…", self.editarPadrao.emit), ("Apagar o padrão…", self.apagarPadrao.emit)]
        for texto, funcao in comandos:
            acao = QAction(texto, menu)
            acao.triggered.connect(lambda _=False, f=funcao: f(ident))
            menu.addAction(acao)
        return menu


class ModoCategorias:
    """A parte da janela da vista de trabalho que conduz os cliques do modelo escolhido na biblioteca e guarda os padrões do usuário."""

    def _montar_categorias(self) -> None:
        self.modelo: ct.Modelo | None = None
        self.recusado = ""                                       # por que a última peça clicada não entrou, à frente da instrução
        self.categorias = LigacoesPorCategoria(PadroesDeLigacao(pai=self))
        self.categorias.escolhido.connect(self.usar)
        self.categorias.editarPadrao.connect(self.editar_padrao)
        self.categorias.apagarPadrao.connect(self.apagar_padrao)

    def abrir_categorias(self) -> None:
        self.abas.setCurrentWidget(self.categorias)
        self.categorias.procura.setFocus()

    def _usar_modelo(self, ident: str) -> None:
        m = self.categorias.padroes.modelo(ident)
        if m is None:                                            # o Enter repete um padrão que já se apagou
            self.usar("selecionar")
            self.avisar("Este padrão não existe mais.")
            return
        if not m.tipo:
            self.categorias.marcar("")
            self.usar("selecionar")
            self.calculadoraPedida.emit(m.calculadora)
            return
        if m.da_estrutura:
            self._usar_escada(m)
            return
        if m.tipo == lgm.ENRIJECEDORES and not self.em_3d:       # vai no ponto clicado, que só o 3D dá (MET.36b)
            self.abrir_3d()
        if ident not in self.categorias.por_id:
            self.categorias._reler()  # noqa: SLF001 — salvo noutro computador depois da última leitura
        self.selecao = frozenset()                               # a ordem é a dos cliques
        self._usar_ligacao(m.tipo, modelo=m)
        self.categorias.ir_para(ident)

    # --- as escadas (AS.11b) ------------------------------------------------------------------------------------------
    def _usar_escada(self, m: ct.Modelo) -> None:
        """A ferramenta da macro com os valores da figura. Do 3D, ela leva à última vista plana."""
        if not m.por_pontos:
            self.selecao = frozenset()                           # começa sem peça
        self.usar(m.tipo)
        self.modelo, self.ultima_ligacao = m, m.id
        if m.id not in self.categorias.por_id:
            self.categorias._reler()  # noqa: SLF001 — salvo noutro computador depois da última leitura
        self.painel.mostrar_modelo(m)
        self.categorias.ir_para(m.id)
        self._altura_da_escada()
        self._dizer_o_ponto()
        self._dizer_o_apoio()
        self.quadro.setFocus()

    def _altura_da_escada(self) -> None:
        """Na planta a altura é a do painel, e o campo dela aparece; na vista de lado, a do segundo ponto."""
        if self.modelo is not None and self.modelo.por_pontos and not self.em_3d:
            self.painel.levar({**self.painel.valores(), "subida": cj.ATE_O_PONTO if self.vista.vertical else cj.PELA_ALTURA})

    def _largar_escada(self) -> ct.Modelo | None:
        """O modelo com que se acaba de criar a escada, já fora da mão."""
        m, self.modelo, self.recusado = self.modelo, None, ""
        if m is not None:
            self.categorias.marcar("")
            self.rotulo_instrucao.setStyleSheet("")
        return m

    def _dizer_o_ponto(self) -> None:
        """A linha de instrução da escada escolhida: o ponto que falta, na planta ou na vista de lado."""
        m = self.modelo
        if m is None or not m.por_pontos or self.em_3d:
            return
        planta, k = not self.vista.vertical, len(self.quadro.marcados)
        if k:
            self.recusado = ""
        passos = [p.na(planta) for p in m.passos]
        depois = f" Depois, {passos[k + 1][0].lower()}{passos[k + 1][1:]}." if k + 1 < len(passos) else ""
        nivel = f" Ela sobe do nível desta planta ({formatar_numero(self.vista.origem[2] + 0.0, 2)} m) a altura do painel." if planta and not k else ""
        self.instruir(f"{m.titulo} ({k + 1} de {len(passos)}): {self.recusado + ' ' if self.recusado else ''}{passos[k]}.{depois}{nivel} Esc {'larga o ponto' if k else 'sai'}.")

    def _nome_da_peca(self, ident: str) -> str:
        """O nome de qualquer peça que a vista deixa clicar: de aço, de concreto ou um grupo de parafusos."""
        return cm.localizar(self.edificio, ident)[3].nome

    def _dizer_o_apoio(self) -> None:
        """A linha de instrução do guarda-corpo: a peça que falta ou as que ele já tem, e o que o impede."""
        m = self.modelo
        if m is None or not m.da_estrutura or m.por_pontos or self.em_3d:
            return
        falta, do_clique = f"{m.passos[0].texto}. Esc sai.", self.recusado
        if self.selecao:
            piso = self._piso_de(self.selecao)
            nomes = [piso.nome] if piso is not None else sorted(map(self._nome_da_peca, self.selecao))
            serve = self.painel.botao_aplicar.isEnabled()
            if not serve:
                self.recusado = self.recusado or self.painel.resumo.text()
            falta = f"{'Em ' + ', '.join(nomes) if len(nomes) <= 3 else f'Em {len(nomes)} peças'}. {m.mais}. {'Enter cria. ' if serve else ''}Esc sai."
        self.instruir(f"{m.titulo}: {self.recusado + ' ' if self.recusado else ''}{falta}")
        self.recusado = do_clique                                # o motivo do painel se relê a cada valor mudado

    # --- os padrões do usuário (MET.38c) ------------------------------------------------------------------------------
    def _modelo_do_painel(self) -> ct.Modelo:
        """O de fábrica de que sai o padrão: o da figura escolhida ou o mais parecido com a ligação do painel."""
        if self.modelo is not None:
            p = self.categorias.do_usuario.get(self.modelo.id)
            m = ct.POR_ID.get(p.modelo) if p is not None else self.modelo
            if m is not None and m.tipo == self.modelo.tipo:
                return m
        if self._painel_do_padrao() is self.painel:
            return ct.mais_parecido(self.painel.tipo, self.painel.valores())
        tipo = self.tipo_da_ligacao or self.ligacao.tipo
        pecas = self.ligacao.pecas if self.ligacao is not None else self.ordem
        em_pe = any(not ct.recusa(self.edificio, ct.Passo("", ct.PILAR), i) for i in pecas) if pecas else None
        return ct.mais_parecido(tipo, self.painel_ligacao.valores(), em_pe)

    def _painel_do_padrao(self):
        """O painel aberto: o da ligação ou o da escada."""
        return self.painel_ligacao if self.tipo_da_ligacao or self.ligacao is not None else self.painel

    def salvar_padrao(self) -> bool:
        """Os valores do painel, com nome e código do usuário."""
        painel = self._painel_do_padrao()
        if painel is self.painel and not self.tipo_da_macro and self.macro is None:
            return False
        if not painel.valido():
            self.avisar("Corrija os valores marcados antes de salvar o padrão.")
            return False
        base, padroes = self._modelo_do_painel(), self.categorias.padroes
        novo = pl.do_painel(base, self.painel.valores() if painel is self.painel else self._valores_a_guardar(), "", pl.proximo_codigo(padroes.ler(), base.categoria))
        atual = padroes.por_id(self.modelo.id) if self.modelo is not None else None
        janela = JanelaPadrao(novo, base, padroes, atual, self)
        if not janela.exec():
            return False
        janela.padrao.figura = figura_do_padrao(janela.padrao)
        return self._gravar_padrao(janela.padrao, f"Padrão {janela.padrao.codigo} salvo em «{base.categoria}».")

    def _gravar_padrao(self, p: pl.Padrao, aviso: str) -> bool:
        padroes = self.categorias.padroes
        if not padroes.guardar(p):
            QMessageBox.warning(self, "Meu padrão", padroes.problema)
            return False
        if self.modelo is not None and self.modelo.id == p.na_biblioteca:
            self.modelo = padroes.modelo(p.na_biblioteca)
            self._painel_do_padrao().titulo.setText(self.modelo.titulo)
            if self.modelo.da_estrutura:
                self._dizer_o_ponto()
                self._dizer_o_apoio()
            else:
                self._atualizar_ligacao()
        self.abas.setCurrentWidget(self.categorias)
        self.categorias.ir_para(p.na_biblioteca)
        self.categorias.marcar(self.modelo.id if self.modelo is not None else "")
        self.avisar(aviso)
        return True

    def editar_padrao(self, ident: str) -> bool:
        from copy import deepcopy
        p = self.categorias.padroes.por_id(ident)
        if p is None:
            return False
        janela = JanelaPadrao(deepcopy(p), self.categorias.por_id[ident], self.categorias.padroes, None, self)
        return bool(janela.exec()) and self._gravar_padrao(janela.padrao, f"Padrão {janela.padrao.codigo} mudado.")

    def apagar_padrao(self, ident: str) -> bool:
        p = self.categorias.padroes.por_id(ident)
        if p is None or QMessageBox.question(self, "Apagar padrão", f"Apagar o padrão «{p.codigo} {p.nome}»?\n\nO que já foi criado com ele fica como está.") \
                != QMessageBox.StandardButton.Yes:
            return False
        if self.modelo is not None and self.modelo.id == ident:
            self.usar("selecionar")
        if not self.categorias.padroes.apagar(p):
            QMessageBox.warning(self, "Meu padrão", self.categorias.padroes.problema)
            return False
        self.avisar(f"Padrão {p.codigo} apagado.")
        return True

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
                self.avisar(f"{self.ligacao.nome} criada. Enter repete «{m.titulo}».")
            return
        self.recusado = self.painel_ligacao.resumo.text() or "Estas peças não formam esta ligação."
        self.definir_selecao(self.selecao - {ident})             # o passo se repete com outra peça
        self._por_na_ordem()
        self._atualizar_ligacao()
