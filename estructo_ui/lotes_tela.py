"""AS.8b: o lote e a fase das peças de aço escolhidas, no alto do painel Propriedades, e a escolha das cores do 3D por lote ou fase."""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QComboBox, QHBoxLayout, QLabel, QSizePolicy, QWidget

from estructo.aplicacoes import cores_aco as ca
from estructo.aplicacoes import listas_aco as li
from estructo.modelo import comandos as cm
from estructo.modelo import lotes_aco as la
from estructo_ui.entrada import MISTO

DICAS = {ca.LOTE: "Lote das peças de aço escolhidas: o que a fábrica entrega junto. Digite ou escolha; vale na hora.",
         ca.FASE: "Fase das peças de aço escolhidas: a etapa da montagem. Digite ou escolha; vale na hora."}


class FaixaDeLotes(QWidget):
    definido = Signal(str, str, object)              # (campo, nome, ids das peças); nome vazio tira

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("faixaDeLotes")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(8, 0, 8, 4)
        linha.setSpacing(6)
        self.ids: frozenset[str] = frozenset()
        self._valores: dict[str, frozenset] = {}
        self._nomes: dict[str, list[str]] = {}
        self.campos: dict[str, QComboBox] = {}
        for campo in ca.LOTES:
            caixa = QComboBox(editable=True, objectName=f"propriedade_{campo}", toolTip=DICAS[campo])
            caixa.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
            caixa.setCompleter(None)                         # senão «Lote 1» vira o «Lote 10» que já existe
            caixa.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            caixa.lineEdit().setMaxLength(la.TAMANHO)
            caixa.activated.connect(lambda k, c=campo: self._definir(c, self.campos[c].itemData(k)))
            caixa.lineEdit().editingFinished.connect(lambda c=campo: self._digitado(c))
            linha.addWidget(QLabel(ca.NOMES[campo]))
            linha.addWidget(caixa, 1)
            self.campos[campo] = caixa
        self.hide()

    def mostrar(self, valores: dict[str, frozenset], nomes: dict[str, list[str]], ids) -> None:
        """`valores`: {campo: os lotes das peças escolhidas}. `nomes`: os que a obra já tem."""
        mesmas = self.ids == frozenset(ids)
        if not mesmas:
            self._aplicar_o_digitado()
        self.ids, self._valores, self._nomes = frozenset(ids), dict(valores), dict(nomes)
        for campo, caixa in self.campos.items():
            digitado = caixa.currentText() if mesmas and caixa.lineEdit().isModified() else None
            caixa.blockSignals(True)
            caixa.clear()
            caixa.addItem(f"Sem {campo}", "")
            for nome in nomes[campo]:
                caixa.addItem(nome, nome)
            self._escrever(campo)
            if digitado is not None:                         # o painel se refez no meio da digitação
                caixa.setEditText(digitado)
                caixa.lineEdit().setModified(True)
            caixa.blockSignals(False)
        self.show()

    def esconder(self) -> None:
        self._aplicar_o_digitado()
        self.ids = frozenset()
        self.hide()

    def _aplicar_o_digitado(self) -> None:
        """O clique no 3D não tira o foco do campo: o que foi digitado vai para as peças de antes, depois que a seleção nova terminar de entrar."""
        for campo, caixa in self.campos.items():
            if self.ids and caixa.lineEdit().isModified():
                caixa.lineEdit().setModified(False)
                nome, ids = self._nome(campo, caixa.currentText()), self.ids
                if self._valores[campo] != {nome}:
                    QTimer.singleShot(0, self, lambda c=campo, n=nome, i=ids: self.definido.emit(c, n, i))

    def _escrever(self, campo: str) -> None:
        caixa, atuais = self.campos[campo], self._valores[campo]
        caixa.lineEdit().setPlaceholderText(MISTO if len(atuais) > 1 else f"Sem {campo}")
        caixa.setCurrentIndex(-1)
        caixa.setEditText(next(iter(atuais)) if len(atuais) == 1 else "")
        caixa.lineEdit().setModified(False)

    def repetir(self, outra: FaixaDeLotes) -> None:
        if outra.isHidden():
            self.esconder()
        else:
            self.mostrar(outra._valores, outra._nomes, outra.ids)

    def _digitado(self, campo: str) -> None:
        if self.campos[campo].lineEdit().isModified():
            self._definir(campo, self.campos[campo].currentText())

    def _nome(self, campo: str, texto: str) -> str:
        """«lote 1» é o «Lote 1» que já existe, e «Sem lote» não é nome de lote."""
        texto = " ".join((texto or "").split())
        if texto.casefold() == f"sem {campo}":
            return ""
        return next((n for n in self._nomes[campo] if n.casefold() == texto.casefold()), texto)

    def _definir(self, campo: str, nome: str) -> None:
        nome = self._nome(campo, nome)
        mudou = self._valores[campo] != {nome}
        if not mudou:
            self._escrever(campo)
            return
        self.campos[campo].lineEdit().setModified(False)      # ao perder o foco, o campo não aplica de novo
        self.definido.emit(campo, nome, self.ids)


def edificio_das(edificios, ids):
    """O edifício que tem peças de aço entre `ids`, ou None. O clique no 3D pode ser noutro que não o do pavimento de trabalho."""
    return next((e for e in edificios if e is not None and not ids.isdisjoint(ca.elementos(e))), None) if ids else None


def de_aco(edificio, ids) -> frozenset[str]:
    """As peças de aço entre `ids`."""
    return frozenset(ids).intersection(ca.elementos(edificio)) if edificio is not None else frozenset()


def preencher(faixa: FaixaDeLotes, edificio, ids) -> None:
    """A faixa das peças de aço entre `ids`; some se não há nenhuma."""
    lidos = {campo: ca.valores(edificio, campo, ids) for campo in ca.LOTES} if edificio is not None and ids else {}
    if not lidos or not lidos[ca.LOTE]:
        faixa.esconder()
        return
    faixa.mostrar({c: frozenset().union(*v.values()) for c, v in lidos.items()}, {c: ca.nomes(edificio, c) for c in ca.LOTES}, lidos[ca.LOTE])


def definir(projeto, edificio, executor: Callable, campo: str, nome: str, ids) -> str:
    """Põe as peças que levam estes elementos no lote ou na fase. Devolve o que dizer na barra."""
    QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
    try:
        todas = li.pecas(edificio, projeto.criterios)
    finally:
        QApplication.restoreOverrideCursor()
    escolhidas = li.do_modelo(todas, ids)
    if not escolhidas:
        return f"Sem {campo}: a peça ainda não tem detalhe de fabricação"
    try:
        dif = li.definir(edificio, escolhidas, todas, **{campo: nome})
    except cm.ComandoRecusado as recusa:
        return f"Não foi possível: {recusa}"
    return dif.descricao if executor(dif) else ""
