"""Componentes de entrada reutilizáveis (B.5).

- `CampoNumerico`: valor guardado na unidade interna, mostrado na unidade de apresentação
  (unidade fora do campo, como no Conceito A); validação com ícone e texto, nunca só cor;
  valores mistos em seleção múltipla mostram "(vários)" e só mudam se o usuário digitar.
- `CampoEscolha`: lista de opções, com estado misto.
- `BarraAplicarCancelar`: Aplicar (principal) e Cancelar; Aplicar só fica ativo com tudo válido
  e algo alterado.
- `TabelaEditavel`: colunas declaradas (texto, número com grandeza, escolha), validação célula a
  célula com ícone e dica.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton,
    QSizePolicy, QStyledItemDelegate, QTableView, QWidget,
)

from estructo import unidades as u
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone, pintar

MISTO = "(vários)"
NAO_DEFINIDO = "(não definido)"


from estructo.propriedades import VALOR_MISTO, _Misto  # marcador único domínio/tela


class Mensagem(QWidget):
    """Linha de mensagem com ícone + texto (erro ou aviso)."""

    def __init__(self) -> None:
        super().__init__()
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(4)
        self.simbolo = QLabel()
        self.texto = QLabel()
        self.texto.setWordWrap(True)
        linha.addWidget(self.simbolo, 0, Qt.AlignmentFlag.AlignTop)
        linha.addWidget(self.texto, 1)
        self.hide()

    def mostrar(self, texto: str, tipo: str = "erro") -> None:
        self.simbolo.setPixmap(icone("erro" if tipo == "erro" else "aviso").pixmap(14, 14))
        cor = CORES.vermelho if tipo == "erro" else CORES.ambar
        self.texto.setStyleSheet(f"color:{cor};")
        self.texto.setText(texto)
        self.show()

    def limpar(self) -> None:
        self.texto.clear()
        self.hide()


class CampoNumerico(QWidget):
    """Campo numérico com grandeza física. `valor()` devolve sempre a unidade interna."""

    valorAlterado = Signal(object)   # float interno, emitido só quando válido
    validadeAlterada = Signal(bool)

    def __init__(self, grandeza: str, valor: float | None = None, *, unidade: str | None = None,
                 minimo: float | None = None, maximo: float | None = None, minimo_inclusivo: bool = True,
                 casas: int = 2, obrigatorio: bool = True,
                 validar: Callable[[float], str | None] | None = None) -> None:
        super().__init__()
        self.grandeza = grandeza
        self.unidade = unidade or u.unidade_de_apresentacao(grandeza)
        u.grandeza(grandeza).fator(self.unidade)  # falha cedo se a unidade não serve
        self.minimo, self.maximo, self.minimo_inclusivo = minimo, maximo, minimo_inclusivo
        self.casas, self.obrigatorio, self._validar_extra = casas, obrigatorio, validar
        self._valor: float | None | _Misto = None
        self._valido = True
        self._original: float | None | _Misto = None

        grade = QGridLayout(self)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setHorizontalSpacing(6)
        grade.setVerticalSpacing(2)
        self.editor = QLineEdit()
        self.editor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.rotulo_unidade = QLabel(self.unidade)
        # a unidade não encolhe com o painel estreito ("cm" aparecia cortado como "m", 10/11/2026)
        self.rotulo_unidade.setMinimumWidth(max(36, self.rotulo_unidade.fontMetrics().horizontalAdvance("kN/m²") + 4))
        self.rotulo_unidade.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.mensagem = Mensagem()
        grade.addWidget(self.editor, 0, 0)
        grade.addWidget(self.rotulo_unidade, 0, 1)
        grade.addWidget(self.mensagem, 1, 0, 1, 2)
        grade.setColumnStretch(0, 1)
        self.editor.textEdited.connect(self._ao_editar)
        self.editor.editingFinished.connect(self._ao_terminar)
        self.definir_valor(valor)
        self.marcar_como_original()

    # --- API ---------------------------------------------------------------------------
    def valor(self) -> float | None | _Misto:
        return self._valor

    def valido(self) -> bool:
        return self._valido

    def _exibido(self, valor) -> str:
        if valor is VALOR_MISTO or valor is None:
            return repr(valor)
        return u.formatar_numero(u.de_interna(valor, self.grandeza, self.unidade), u.casas_de_apresentacao(self.grandeza, self.casas))

    def alterado(self) -> bool:
        # compara o que se vê: redigitar "1,02 tf" sobre 10 kN não é alteração
        return (self._valido and self._valor is not VALOR_MISTO
                and self._exibido(self._valor) != self._exibido(self._original))

    def marcar_como_original(self) -> None:
        self._original = self._valor

    def definir_valor(self, valor: float | None | _Misto) -> None:
        self._valor = valor
        if valor is VALOR_MISTO:
            self.editor.clear()
            self.editor.setPlaceholderText(MISTO)
        else:
            self.editor.setPlaceholderText("")
            self.editor.setText("" if valor is None else
                                u.formatar_numero(u.de_interna(valor, self.grandeza, self.unidade), u.casas_de_apresentacao(self.grandeza, self.casas)))
        self._definir_estado(None)

    def definir_unidade(self, unidade: str) -> None:
        u.grandeza(self.grandeza).fator(unidade)
        self.unidade = unidade
        self.rotulo_unidade.setText(unidade)
        self.definir_valor(self._valor)  # volta ao último valor válido, na unidade nova


    # --- interno -----------------------------------------------------------------------
    def _limites_texto(self, valor_interno: float) -> str | None:
        def ap(v: float) -> str:
            return f"{u.formatar_numero(u.de_interna(v, self.grandeza, self.unidade), u.casas_de_apresentacao(self.grandeza, self.casas))} {self.unidade}".strip()
        if self.minimo is not None:
            if valor_interno < self.minimo or (not self.minimo_inclusivo and valor_interno == self.minimo):
                sinal = "≥" if self.minimo_inclusivo else ">"
                return f"Valor inválido: deve ser {sinal} {ap(self.minimo)}."
        if self.maximo is not None and valor_interno > self.maximo:
            return f"Valor inválido: deve ser ≤ {ap(self.maximo)}."
        return None

    def _interpretar(self, texto: str) -> tuple[float | None | _Misto, str | None]:
        if not texto.strip():
            if self._original is VALOR_MISTO:
                self.editor.setPlaceholderText(MISTO)
                return VALOR_MISTO, None
            return None, ("Campo obrigatório." if self.obrigatorio else None)
        try:
            interno = u.para_interna(u.ler_numero(texto), self.grandeza, self.unidade)
        except u.NumeroAmbiguo as erro:
            return None, f"Valor ambíguo: {erro}"
        except ValueError:
            return None, "Valor inválido: digite um número (vírgula decimal)."
        erro = self._limites_texto(interno) or (self._validar_extra(interno) if self._validar_extra else None)
        return interno, erro

    def _ao_editar(self, texto: str) -> None:
        if texto:
            self.editor.setPlaceholderText("")
        valor, erro = self._interpretar(texto)
        self._definir_estado(erro)
        if erro is None:
            self._valor = valor
            if valor is not VALOR_MISTO:
                self.valorAlterado.emit(valor)

    def _ao_terminar(self) -> None:
        if self._valido and isinstance(self._valor, float):
            self.editor.setText(u.formatar_numero(u.de_interna(self._valor, self.grandeza, self.unidade), u.casas_de_apresentacao(self.grandeza, self.casas)))

    def _definir_estado(self, erro: str | None) -> None:
        valido = erro is None
        self.editor.setProperty("estado", "" if valido else "invalido")
        self.editor.style().unpolish(self.editor)
        self.editor.style().polish(self.editor)
        if valido:
            self.mensagem.limpar()
            self.editor.setToolTip("")
        else:
            self.mensagem.mostrar(erro, "erro")
            self.editor.setToolTip(erro)
        if valido != self._valido:
            self._valido = valido
            self.validadeAlterada.emit(valido)


class CampoEscolha(QComboBox):
    escolhaAlterada = Signal(object)

    def __init__(self, opcoes: Sequence[tuple[str, Any]], valor: Any = None) -> None:
        super().__init__()
        self._opcoes = list(opcoes)
        for rotulo, dado in self._opcoes:
            self.addItem(rotulo, dado)
        self._original: Any = None
        self.definir_valor(valor)
        self.marcar_como_original()
        self.activated.connect(self._ao_escolher)

    def trocar_opcoes(self, opcoes: Sequence[tuple[str, Any]], valor: Any) -> None:
        """Outra lista, já com o valor escolhido, sem avisar como escolha do usuário."""
        self._opcoes = list(opcoes)
        self.clear()
        for rotulo, dado in self._opcoes:
            self.addItem(rotulo, dado)
        self.definir_valor(valor)

    def valor(self) -> Any:
        if self.currentIndex() < 0 or self.currentData() is VALOR_MISTO:
            return VALOR_MISTO
        return self.currentData()

    def _remover_marcador(self) -> None:
        if self.count() and self.itemData(0) is VALOR_MISTO:
            self.removeItem(0)

    def definir_valor(self, valor: Any, estrito: bool = False) -> None:
        """Sem valor ou valor fora das opções vira um marcador sem escolha (não quebra a tela);
        com `estrito=True`, valor fora das opções é erro."""
        self._remover_marcador()
        if valor is VALOR_MISTO:
            marcador = MISTO
        elif valor is None:
            marcador = NAO_DEFINIDO
        elif self.findData(valor) < 0:
            if estrito:
                raise ValueError(f"opção inexistente: {valor!r}")
            marcador = f"({valor} fora das opções)"
        else:
            self.setCurrentIndex(self.findData(valor))
            return
        self.insertItem(0, marcador, VALOR_MISTO)
        self.setCurrentIndex(0)

    def marcar_como_original(self) -> None:
        self._original = self.valor()

    def alterado(self) -> bool:
        return self.valor() is not VALOR_MISTO and self.valor() != self._original

    def valido(self) -> bool:
        return True

    def _ao_escolher(self, _indice: int) -> None:
        if self.valor() is not VALOR_MISTO:
            atual = self.currentData()
            self._remover_marcador()
            self.setCurrentIndex(self.findData(atual))
            self.escolhaAlterada.emit(self.valor())


class CampoChave(CampoEscolha):
    """AB.6 (06/12/2026, pedido do Eng. Rodrigo: «chaves seletores de fácil manipulação»): escolha Sim/Não desenhada
    como chave liga/desliga. Continua uma `CampoEscolha` (mesmos dados, sinais e API de lista), só muda o desenho e o
    clique: um clique alterna; vários valores mostram a chave no meio, e o clique liga."""

    LARGURA, ALTURA = 38, 20

    def __init__(self, opcoes, valor=None) -> None:
        super().__init__(opcoes, valor)
        self.setObjectName("campoChave")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    @staticmethod
    def serve(opcoes) -> bool:
        return len(opcoes) == 2 and {d for _r, d in opcoes} == {True, False} and \
            all(isinstance(d, bool) for _r, d in opcoes)

    def sizeHint(self) -> QSize:
        return QSize(self.LARGURA + 10 + self.fontMetrics().horizontalAdvance(MISTO), 26)

    minimumSizeHint = sizeHint

    def _alternar(self) -> None:
        if not self.isEnabled():
            return
        novo = not (self.valor() is True)
        indice = self.findData(novo)
        self.setCurrentIndex(indice)
        self.activated.emit(indice)

    def mousePressEvent(self, evento) -> None:
        if evento.button() == Qt.MouseButton.LeftButton:
            self._alternar()
            evento.accept()

    def keyPressEvent(self, evento) -> None:
        if evento.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._alternar()
        else:
            evento.ignore()

    def wheelEvent(self, evento) -> None:  # a rolagem do painel não muda a chave
        evento.ignore()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        valor = self.valor()
        w, h = self.LARGURA, self.ALTURA
        y = (self.height() - h) / 2
        ligada = valor is True
        fundo = CORES.petroleo if ligada else CORES.borda_forte
        if not self.isEnabled():
            fundo = CORES.texto_desabilitado
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(fundo))
        p.drawRoundedRect(QRectF(1, y, w, h), h / 2, h / 2)
        p.setBrush(QColor("#FFFFFF"))
        x = 1 + (w - h + 2 if ligada else (w - h) / 2 + 1 if valor is VALOR_MISTO else 2)
        p.drawEllipse(QRectF(x, y + 2, h - 4, h - 4))
        if self.hasFocus():
            p.setPen(QPen(QColor(CORES.petroleo), 1, Qt.PenStyle.DotLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(0, y - 1, w + 2, h + 2), h / 2 + 1, h / 2 + 1)
        p.setPen(QColor(CORES.texto if self.isEnabled() else CORES.texto_desabilitado))
        texto = self.currentText()
        p.drawText(QRectF(w + 10, 0, self.width() - w - 10, self.height()),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, texto)
        p.end()


class CampoSegmentado(CampoEscolha):
    """AB.6: escolha de 2 ou 3 opções curtas desenhada como seletor segmentado (as opções à vista, um clique). Também
    é uma `CampoEscolha`; a opção escolhida fica cheia na cor principal. ← e → trocam pelo teclado."""

    MAX_OPCOES, LARGURA_MAX = 3, 200

    def __init__(self, opcoes, valor=None) -> None:
        super().__init__(opcoes, valor)
        self.setObjectName("campoSegmentado")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    @classmethod
    def serve(cls, opcoes, metricas) -> bool:
        if not 2 <= len(opcoes) <= cls.MAX_OPCOES:
            return False
        return sum(metricas.horizontalAdvance(str(r)) + 20 for r, _d in opcoes) <= cls.LARGURA_MAX

    def _opcoes_reais(self) -> list[int]:
        return [i for i in range(self.count()) if self.itemData(i) is not VALOR_MISTO]

    def _larguras(self) -> list[float]:
        indices = self._opcoes_reais()
        naturais = [self.fontMetrics().horizontalAdvance(self.itemText(i)) + 20 for i in indices]
        total = sum(naturais) or 1
        return [n * self.width() / total for n in naturais]

    def sizeHint(self) -> QSize:
        return QSize(int(sum(self.fontMetrics().horizontalAdvance(self.itemText(i)) + 20
                             for i in self._opcoes_reais())) + 2, 26)

    minimumSizeHint = sizeHint

    def _escolher(self, indice: int) -> None:
        if not self.isEnabled() or indice == self.currentIndex():
            return
        self.setCurrentIndex(indice)
        self.activated.emit(indice)

    def mousePressEvent(self, evento) -> None:
        if evento.button() != Qt.MouseButton.LeftButton:
            return
        x = 0.0
        for indice, largura in zip(self._opcoes_reais(), self._larguras()):
            if x <= evento.position().x() < x + largura:
                self._escolher(indice)
                break
            x += largura
        evento.accept()

    def keyPressEvent(self, evento) -> None:
        indices = self._opcoes_reais()
        passo = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(evento.key())
        if passo is None or not indices:
            evento.ignore()
            return
        atual = indices.index(self.currentIndex()) if self.currentIndex() in indices else (-1 if passo > 0 else 0)
        self._escolher(indices[max(0, min(len(indices) - 1, atual + passo))])

    def wheelEvent(self, evento) -> None:
        evento.ignore()

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ativo = self.isEnabled()
        borda = QColor(CORES.petroleo if self.hasFocus() else CORES.borda_forte)
        caixa = QRectF(0.5, 1.5, self.width() - 1, self.height() - 3)
        caminho = QPainterPath()
        caminho.addRoundedRect(caixa, 6, 6)
        p.fillPath(caminho, QColor(CORES.fundo_campo))
        p.save()
        p.setClipPath(caminho)
        x = 0.0
        for indice, largura in zip(self._opcoes_reais(), self._larguras()):
            seg = QRectF(x, caixa.top(), largura, caixa.height())
            escolhido = indice == self.currentIndex()
            if escolhido:
                p.fillRect(seg, QColor(CORES.petroleo if ativo else CORES.texto_desabilitado))
            if x > 0:
                p.setPen(QPen(QColor(CORES.borda_forte), 1))
                p.drawLine(QPointF(x, caixa.top()), QPointF(x, caixa.bottom()))
            p.setPen(QColor(CORES.principal_texto if escolhido else
                            (CORES.texto if ativo else CORES.texto_desabilitado)))
            texto = self.fontMetrics().elidedText(self.itemText(indice), Qt.TextElideMode.ElideRight, int(largura) - 6)
            p.drawText(seg, Qt.AlignmentFlag.AlignCenter, texto)
            x += largura
        p.restore()
        p.setPen(QPen(borda, 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(caminho)
        p.end()


class BarraAplicarCancelar(QWidget):
    aplicar = Signal()
    cancelar = Signal()

    def __init__(self, campos: Sequence[QWidget] = ()) -> None:
        super().__init__()
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 6, 0, 0)
        self.botao_cancelar = QPushButton("Cancelar")
        self.botao_aplicar = QPushButton("Aplicar")
        self.botao_aplicar.setProperty("papel", "principal")
        self.botao_aplicar.setDefault(True)
        self.motivo = QLabel()
        pintar(self.motivo, lambda: f"color:{CORES.texto_secundario};")
        # 06/12/2026 (Eng. Rodrigo): caixas e quadros não variam de largura com o botão clicado; o texto do motivo
        # quebra linha e não empurra a janela (largura «Ignored»: só ocupa o que sobra ao lado dos botões).
        self.motivo.setWordWrap(True)
        self.motivo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        linha.addWidget(self.motivo, 1)
        linha.addWidget(self.botao_cancelar)
        linha.addWidget(self.botao_aplicar)
        self.botao_aplicar.clicked.connect(self.aplicar)
        self.botao_cancelar.clicked.connect(self.cancelar)
        self.campos: list[QWidget] = []
        for campo in campos:
            self.acompanhar(campo)
        self.atualizar()

    def acompanhar(self, campo: QWidget) -> None:
        self.campos.append(campo)
        for nome in ("valorAlterado", "validadeAlterada", "escolhaAlterada", "dadosAlterados"):
            sinal = getattr(campo, nome, None)
            if sinal is not None:
                sinal.connect(lambda *_: self.atualizar())
        # pedido de 10/11/2026: Enter num campo aplica, salvo se algum campo estiver inválido (vazio obrigatório)
        editor = campo if isinstance(campo, QLineEdit) else getattr(campo, "editor", None)
        if isinstance(editor, QLineEdit):
            editor.returnPressed.connect(self.enter)
        self.atualizar()

    def enter(self) -> bool:
        from PySide6.QtWidgets import QDialog
        if isinstance(self.window(), QDialog):           # na janela, o Enter já vai ao botão padrão (Aplicar)
            return False
        self.atualizar()
        if not self.botao_aplicar.isEnabled():
            return False
        self.aplicar.emit()
        return True

    def atualizar(self) -> None:
        invalidos = [c for c in self.campos if not c.valido()]
        alterados = any(c.alterado() for c in self.campos)
        self.botao_aplicar.setEnabled(not invalidos and alterados)
        if invalidos:
            self.motivo.setText(f"Corrija {len(invalidos)} campo(s) inválido(s)")
        elif not alterados:
            self.motivo.setText("Nada alterado")
        else:
            self.motivo.setText("")


# --- tabela editável -------------------------------------------------------------------
@dataclass(frozen=True)
class Coluna:
    chave: str
    titulo: str
    grandeza: str | None = None           # None = texto
    unidade: str | None = None
    casas: int = 2
    minimo: float | None = None
    maximo: float | None = None
    opcoes: tuple[str, ...] = field(default_factory=tuple)  # escolha entre textos
    editavel: bool = True
    obrigatorio: bool = False

    def unidade_efetiva(self) -> str | None:
        if self.grandeza is None:
            return None
        return self.unidade or u.unidade_de_apresentacao(self.grandeza)


class ModeloTabela(QAbstractTableModel):
    dadosAlterados = Signal()

    def __init__(self, colunas: Sequence[Coluna], linhas: Sequence[dict[str, Any]] = ()) -> None:
        super().__init__()
        self.colunas = list(colunas)
        self.linhas: list[dict[str, Any]] = [dict(l) for l in linhas]
        self.erros: dict[tuple[int, int], str] = {}
        self._original = [dict(l) for l in self.linhas]

    def rowCount(self, pai=QModelIndex()) -> int:  # noqa: N802
        return 0 if pai.isValid() else len(self.linhas)

    def columnCount(self, pai=QModelIndex()) -> int:  # noqa: N802
        return 0 if pai.isValid() else len(self.colunas)

    def headerData(self, secao, orientacao, papel=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if papel != Qt.ItemDataRole.DisplayRole:
            return None
        if orientacao == Qt.Orientation.Horizontal:
            c = self.colunas[secao]
            un = c.unidade_efetiva()
            return f"{c.titulo} ({un})" if un else c.titulo
        return str(secao + 1)

    def flags(self, indice):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if self.colunas[indice.column()].editavel:
            base |= Qt.ItemFlag.ItemIsEditable
        return base

    def _texto(self, linha: int, coluna: Coluna) -> str:
        valor = self.linhas[linha].get(coluna.chave)
        if valor is None:
            return ""
        if coluna.grandeza is None:
            return str(valor)
        if isinstance(valor, str):  # texto inválido guardado para correção
            return valor
        return u.formatar_numero(u.de_interna(valor, coluna.grandeza, coluna.unidade_efetiva()), u.casas_de_apresentacao(coluna.grandeza, coluna.casas))

    def data(self, indice, papel=Qt.ItemDataRole.DisplayRole):
        r, k = indice.row(), indice.column()
        coluna = self.colunas[k]
        erro = self.erros.get((r, k))
        if papel in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            return self._texto(r, coluna)
        if papel == Qt.ItemDataRole.DecorationRole and erro:
            return icone("erro")
        if papel == Qt.ItemDataRole.ToolTipRole and erro:
            return erro
        if papel == Qt.ItemDataRole.TextAlignmentRole and coluna.grandeza is not None:
            return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if papel == Qt.ItemDataRole.BackgroundRole and erro:
            from PySide6.QtGui import QColor
            return QColor(CORES.vermelho_fundo)
        return None

    def setData(self, indice, texto, papel=Qt.ItemDataRole.EditRole):  # noqa: N802
        if papel != Qt.ItemDataRole.EditRole:
            return False
        r, k = indice.row(), indice.column()
        coluna = self.colunas[k]
        texto = str(texto)
        erro = None
        if coluna.grandeza is None:
            if coluna.opcoes and texto not in coluna.opcoes:
                erro = f"Escolha uma das opções: {', '.join(coluna.opcoes)}."
            valor: Any = texto
        elif not texto.strip():
            valor = None
            if coluna.obrigatorio:
                erro = "Campo obrigatório."
        else:
            try:
                valor = u.para_interna(u.ler_numero(texto), coluna.grandeza, coluna.unidade_efetiva())
                interno_min = coluna.minimo
                if interno_min is not None and valor < interno_min:
                    erro = f"Valor inválido: mínimo {self._ap(coluna, interno_min)}."
                if coluna.maximo is not None and valor > coluna.maximo:
                    erro = f"Valor inválido: máximo {self._ap(coluna, coluna.maximo)}."
            except u.NumeroAmbiguo as e:
                valor, erro = texto, f"Valor ambíguo: {e}"
            except ValueError:
                valor, erro = texto, "Valor inválido: digite um número (vírgula decimal)."
        self.linhas[r][coluna.chave] = valor
        if erro:
            self.erros[(r, k)] = erro
        else:
            self.erros.pop((r, k), None)
        self.dataChanged.emit(indice, indice)
        self.dadosAlterados.emit()
        return True

    @staticmethod
    def _ap(coluna: Coluna, interno: float) -> str:
        return f"{u.formatar_numero(u.de_interna(interno, coluna.grandeza, coluna.unidade_efetiva()), u.casas_de_apresentacao(coluna.grandeza, coluna.casas))} {coluna.unidade_efetiva()}"

    def adicionar_linha(self, linha: dict[str, Any] | None = None) -> None:
        self.beginInsertRows(QModelIndex(), len(self.linhas), len(self.linhas))
        self.linhas.append(dict(linha or {}))
        self.endInsertRows()
        self.dadosAlterados.emit()

    def remover_linha(self, r: int) -> None:
        self.beginRemoveRows(QModelIndex(), r, r)
        del self.linhas[r]
        self.erros = {(rr - (rr > r), kk): e for (rr, kk), e in self.erros.items() if rr != r}
        self.endRemoveRows()
        self.dadosAlterados.emit()

    def valido(self) -> bool:
        return not self.erros

    def _textos(self, linhas) -> list[list[str]]:
        guardadas, self.linhas = self.linhas, linhas
        try:
            return [[self._texto(r, c) for c in self.colunas] for r in range(len(linhas))]
        finally:
            self.linhas = guardadas

    def alterado(self) -> bool:
        # compara o que se vê, como o CampoNumerico
        return self._textos(self.linhas) != self._textos(self._original)


class _DelegadoEscolha(QStyledItemDelegate):
    def __init__(self, opcoes: Sequence[str], pai=None) -> None:
        super().__init__(pai)
        self.opcoes = list(opcoes)

    def createEditor(self, pai, opcao, indice):  # noqa: N802
        editor = QComboBox(pai)
        editor.addItems(self.opcoes)
        return editor

    def setEditorData(self, editor, indice):  # noqa: N802
        editor.setCurrentText(indice.data(Qt.ItemDataRole.EditRole))

    def setModelData(self, editor, modelo, indice):  # noqa: N802
        modelo.setData(indice, editor.currentText())


class TabelaEditavel(QTableView):
    dadosAlterados = Signal()

    def __init__(self, colunas: Sequence[Coluna], linhas: Sequence[dict[str, Any]] = ()) -> None:
        super().__init__()
        self.modelo = ModeloTabela(colunas, linhas)
        self.setModel(self.modelo)
        self.modelo.dadosAlterados.connect(self.dadosAlterados)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._delegados = []
        for k, coluna in enumerate(colunas):
            if coluna.opcoes:
                d = _DelegadoEscolha(coluna.opcoes, self)
                self._delegados.append(d)
                self.setItemDelegateForColumn(k, d)

    def valido(self) -> bool:
        return self.modelo.valido()

    def alterado(self) -> bool:
        return self.modelo.alterado()
