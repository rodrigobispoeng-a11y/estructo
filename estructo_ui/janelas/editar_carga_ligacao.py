"""MET.13f: mudar a carga da ligação no próprio 3D. O clique na seta, no arco ou no valor abre ali um campo com o esforço da tabela; Enter aplica,
Tab passa ao esforço seguinte, também aos que estão em zero e não têm seta, e Esc ou o clique fora largam. É o mesmo jeito das cotas da ligação no 3D
do modelo (MET.36). Quem guarda os esforços continua sendo a tabela da calculadora."""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QLineEdit

from estructo import unidades as un
from estructo.aco import ligacao_tipos as lt
from estructo_ui.janelas import cargas_ligacao as cg
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

LARGURA = 84


class _Linha(QLineEdit):
    aplicada = Signal()
    outra = Signal(int)                                     # 1 = o esforço seguinte; -1 = o anterior
    largada = Signal()
    esc_proprio = True                                      # `teclas_globais`: o Esc larga o campo, não fecha a calculadora

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        if ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.aplicada.emit()                            # aceito aqui: o Enter não chega à janela
        elif ev.key() == Qt.Key.Key_Escape:
            self.largada.emit()
        else:
            super().keyPressEvent(ev)

    def focusNextPrevChild(self, frente: bool) -> bool:  # noqa: N802
        self.outra.emit(1 if frente else -1)
        return True

    def focusOutEvent(self, ev) -> None:  # noqa: N802
        super().focusOutEvent(ev)
        if ev.reason() != Qt.FocusReason.PopupFocusReason:  # o menu de copiar e colar é do próprio campo
            self.largada.emit()


class CampoDaCarga(QFrame):
    """«Vz [ -6,12 ] tf», por cima do 3D."""

    def __init__(self, pai) -> None:
        super().__init__(pai)
        self.setObjectName("campoDaCarga")
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)          # por cima da área do VTK, que é nativa
        self.nome, self.linha, self.unidade = QLabel(), _Linha(), QLabel()
        self.linha.setObjectName("valorDaCarga")
        self.linha.setFixedWidth(LARGURA)
        self.linha.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.linha.setToolTip("O esforço na ligação, como na tabela. Enter aplica, Tab passa ao seguinte e Esc larga")
        linha = QHBoxLayout(self)
        linha.setContentsMargins(8, 4, 8, 4)
        linha.setSpacing(6)
        for w in (self.nome, self.linha, self.unidade):
            linha.addWidget(w)
        self.errado = False
        pintar(self, self._estilo)
        self.hide()

    def _estilo(self) -> str:
        borda = CORES.vermelho if self.errado else CORES.selecao_vista
        return (f"QFrame#campoDaCarga {{ background: {CORES.fundo_painel}; border: 2px solid {borda}; border-radius: 4px; }}"
                f"QFrame#campoDaCarga QLabel {{ background: transparent; border: none; color: {CORES.texto}; font-weight: 600; }}")

    def marcar(self, errado: bool) -> None:
        if errado != self.errado:
            self.errado = errado
            pintar(self, self._estilo)

    def abrir(self, nome: str, valor: str, unidade: str, x: float, y: float) -> None:
        """Com o meio em (x, y), sem sair do 3D."""
        self.marcar(False)
        self.nome.setText(nome)
        self.unidade.setText(unidade)
        self.linha.setText(valor)
        self.adjustSize()
        pai = self.parentWidget()
        self.move(round(max(4, min(x - self.width() / 2, pai.width() - self.width() - 4))), round(max(4, min(y - self.height() / 2, pai.height() - self.height() - 4))))
        self.show()
        self.raise_()
        self.linha.setFocus()
        self.linha.selectAll()


NO_PLANO = ("Vz", "My")                                      # os esforços da metade do banzo no plano da chapa


class EditorDeCargas(QObject):
    """Liga o campo ao clique na vista e à tabela de esforços de `calc`, a calculadora «Ligação metálica»."""

    def __init__(self, calc) -> None:
        super().__init__(calc)
        self.calc = calc
        self.campo = CampoDaCarga(calc.vista.interator or calc.vista)
        self.barra = self.esforco = self._antes = ""
        self._linha, self._onde = 0, (0.0, 0.0)
        calc.vista.cargaClicada.connect(self.abrir)
        self.campo.linha.aplicada.connect(self.aplicar)
        self.campo.linha.outra.connect(self.passar)
        self.campo.linha.largada.connect(self.largar)

    # --- onde cada esforço está guardado ------------------------------------------------------------------------------
    def _coluna(self, barra: str, esforco: str) -> int:
        """Na tabela: a do esforço ou a da barra, que vem depois dos seis da viga quando a ligação tem os dois."""
        tipo, barras = self.calc.tipo.currentData(), self._barras()
        if tipo == lt.TRELICA and esforco != "N":            # da outra metade do banzo que acaba no nó, depois das normais
            return 1 + len(barras) + NO_PLANO.index(esforco)
        if barra in barras:
            return 1 + (0 if tipo in lt.SO_BARRAS else len(cg.ESFORCOS)) + barras.index(barra)
        return 1 + cg.ESFORCOS.index(esforco)

    def _barras(self) -> list[str]:
        """As da tabela de barras, com a força no eixo delas."""
        c = self.calc
        return [c._texto(c.barras, i, 0) or f"D{i + 1}" for i in range(c.barras.rowCount())] if c._com_diagonais() else []  # noqa: SLF001

    def _na_tabela(self) -> bool:
        """A tabela tem os esforços de uma viga só; os da outra, com vigas dos dois lados, esperam em `_casos_la`."""
        return not self.calc._dois() or self.barra.endswith(lt.OUTRO) == self.calc._no_outro  # noqa: SLF001

    def _unidade(self) -> tuple[str, str]:
        return ("momento", self.calc.u_m) if self.esforco[0] == "M" else ("forca", self.calc.u_f)

    def _valor(self) -> str:
        c, j = self.calc, self._coluna(self.barra, self.esforco)
        if self._na_tabela():
            return c._texto(c.casos, self._linha, j)  # noqa: SLF001
        return un.formatar_numero(un.de_interna(c._casos_la[self._linha][j - 1], *self._unidade()), 2)  # noqa: SLF001

    def _seguinte(self, passo: int) -> tuple[str, str]:
        c, barras = self.calc, self._barras()
        if c.tipo.currentData() == lt.TRELICA:
            todas = [(b, "N") for b in barras] + [(b, e) for b in (c.metade_do_banzo(),) if b for e in NO_PLANO]
            return todas[(todas.index((self.barra, self.esforco)) + passo) % len(todas)]
        if self.barra in barras:
            return barras[(barras.index(self.barra) + passo) % len(barras)], self.esforco
        if c.tipo.currentData() == lt.EMENDA_L:              # só há a força no eixo
            return self.barra, self.esforco
        return self.barra, cg.ESFORCOS[(cg.ESFORCOS.index(self.esforco) + passo) % len(cg.ESFORCOS)]

    # --- gestos -------------------------------------------------------------------------------------------------------
    def abrir(self, carga: cg.Carga, x: float, y: float) -> None:
        """`x`, `y`: o clique, em pixels do VTK."""
        c, dpr = self.calc, self.campo.parentWidget().devicePixelRatioF() if self.calc.vista.interator else 1.0
        nomes = [c._texto(c.casos, i, 0) or f"ELU {i + 1}" for i in range(c.casos.rowCount())]  # noqa: SLF001
        if not c.previa_em_dia() or not any((k.barra, k.esforco) == (carga.barra, carga.esforco) for k in c.vista.cargas):
            return                                          # a seta clicada era de uma barra que já saiu da entrada
        caso = c.caso_a_vista()
        if caso not in nomes:
            return
        c.animar_bt.setChecked(False)
        self._linha, self._onde = nomes.index(caso), (x / dpr, (c.vista.janela.GetSize()[1] - y) / dpr)
        self._mostrar(carga.barra, carga.esforco)

    def _mostrar(self, barra: str, esforco: str) -> None:
        self.barra, self.esforco = barra, esforco
        self._antes = self._valor()
        self.calc.vista.destacar(barra, esforco)
        varias = self.calc._com_diagonais() or self.calc._dois()  # noqa: SLF001
        nome = {"Vz": "V", "My": "M"}.get(esforco, esforco) if self.calc.tipo.currentData() == lt.TRELICA else esforco          # como na tabela
        self.campo.abrir(f"{nome} {barra}" if varias else nome, self._antes, self._unidade()[1], *self._onde)

    def largar(self) -> None:
        if self.campo.isHidden():
            return
        self.campo.hide()
        self.calc.vista.destacar()
        if self.campo.errado:
            self.calc._avisar("")  # noqa: SLF001

    def passar(self, passo: int) -> None:
        if self._gravar():
            self._mostrar(*self._seguinte(passo))

    def aplicar(self) -> None:
        if self._gravar():
            self.largar()
            self.calc.vista.setFocus()

    def _gravar(self) -> bool:
        """False quando o que está escrito não é número: o campo fica aberto, para corrigir."""
        c, texto = self.calc, self.campo.linha.text().strip() or "0"
        if texto == self._antes:
            self.campo.marcar(False)
            return True
        try:
            valor = un.para_interna(un.ler_numero(texto), *self._unidade())
        except ValueError:
            self.campo.marcar(True)
            c._avisar(f"⚠ {self.esforco}: «{texto}» não é um número")  # noqa: SLF001
            return False
        self.campo.marcar(False)
        j = self._coluna(self.barra, self.esforco)
        c.casos.setCurrentCell(self._linha, j)              # o caso à vista no 3D continua o mesmo
        if self._na_tabela():
            c.escrever_esforco(self._linha, j, texto)
        else:
            v = list(c._casos_la[self._linha])  # noqa: SLF001
            v[j - 1] = valor
            c._casos_la[self._linha] = tuple(v)  # noqa: SLF001
            c._casos_mudaram()  # noqa: SLF001
        c.atualizar_previa()
        return True
