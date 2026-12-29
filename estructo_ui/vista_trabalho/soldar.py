"""Soldar escolhendo as peças, e o + do conjunto soldado (MET.41, pedido do Eng. Rodrigo de 27/12/2026), como no Advance Steel.

`Simbolos` é a parte de cada quadro: desenha os símbolos e diz qual está sob o cursor. `ModoSoldar` é a parte da janela: as peças e a janela
«Soldar peças»; e o Delete no símbolo, que separa as peças.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import QToolTip

from estructo.aplicacoes import simbolos_de_solda as ss
from estructo.modelo import layers_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo_ui.tema import CORES
from estructo_ui.vista_trabalho import quadro as qd

COR = lm.POR_CHAVE["soldas"].cor
BRACO_PX = 7.0
FUNDO_MAXIMO = 1.0                                    # m, do plano da vista ao símbolo que ela mostra
ESCOLHA_AS_PECAS = "Soldar: clique nas peças e aperte Enter. Esc sai."


def pintar_mais(p, c: QPointF, cor, braco: float = BRACO_PX, obra: bool = False) -> None:
    """O + com um contorno da cor do fundo, para aparecer sobre as linhas; na solda de obra, com a bandeira."""
    linhas = [QPointF(c.x() - braco, c.y()), QPointF(c.x() + braco, c.y()), QPointF(c.x(), c.y() - braco), QPointF(c.x(), c.y() + braco)]
    for tom, largura in ((CORES.fundo_vista, 5.5), (cor, 2.5)):
        caneta = QPen(QColor(tom), largura)
        caneta.setCapStyle(Qt.PenCapStyle.FlatCap if tom == cor else Qt.PenCapStyle.SquareCap)
        p.setPen(caneta)
        p.drawLines(linhas)
    if obra:
        x, y = c.x(), c.y() - braco
        p.setPen(QPen(QColor(cor), 1.8))
        p.drawLine(QPointF(x, y), QPointF(x, y - 11))
        p.setBrush(QColor(cor))
        p.drawPolygon(QPolygonF([QPointF(x, y - 11), QPointF(x + 9, y - 7), QPointF(x, y - 3)]))
        p.setBrush(Qt.BrushStyle.NoBrush)


class Simbolos:
    def __init__(self, quadro) -> None:
        self.quadro = quadro
        self.marcas: list[ss.MarcaDeSolda] = []       # do edifício inteiro
        self.ligados = True                           # o layer
        self.sob = ""
        self._visiveis = (None, None, [])

    # --- contas da vista --------------------------------------------------------------------------------------------------
    def projetar(self, ponto) -> tuple[float, float]:
        return self.quadro._ponto_na_tela(ponto).toTuple()  # noqa: SLF001

    def visiveis(self) -> list[ss.MarcaDeSolda]:
        """Os símbolos com pelo menos duas das peças no desenho. De longe, sem o corpo das peças, só os escolhidos."""
        quadro, conteudo = self.quadro, self.quadro.conteudo
        if not self.ligados:
            return []
        if self._visiveis[0] is not conteudo or self._visiveis[1] is not self.marcas:
            ids = {x.peca.id for x in (*conteudo.pecas, *getattr(conteudo, "detalhes", ())) if getattr(x, "situacao", "") != "fora"}
            vista = getattr(conteudo, "vista", None)
            self._visiveis = conteudo, self.marcas, [m for m in self.marcas if sum(i in ids for i in m.pecas) > 1
                                                     and (vista is None or abs(vista.no_plano(m.ponto)[2]) <= FUNDO_MAXIMO)]
        achados = self._visiveis[2]
        return achados if getattr(quadro, "_com_corpo", True) else [m for m in achados if m.soldas & quadro.selecao]

    # --- mouse --------------------------------------------------------------------------------------------------------------
    def apertar(self, ev) -> bool:
        quadro = self.quadro
        if ev.button() != Qt.MouseButton.LeftButton or quadro.alca is not None:
            return False
        q = ev.position().toTuple()
        if quadro.ferramenta != qd.SELECIONAR or (m := ss.na_tela(self.visiveis(), self.projetar, q)) is None:
            return False
        achado = quadro.editor._debaixo(ev.position())  # noqa: SLF001
        if achado is not None and achado[0] != "solda":       # as alças e as cotas ficam por cima; o cordão, por baixo
            return False
        quadro.ultimo_clique = ev.position()                  # o cordão sob o + abre a perna dele, como sem o símbolo
        quadro.pecaClicada.emit(m.id, bool(ev.modifiers() & Qt.KeyboardModifier.ControlModifier))
        return True

    def mover(self, ev) -> bool:
        q = ev.position().toTuple()
        m = ss.na_tela(self.visiveis(), self.projetar, q) if self.quadro.ferramenta == qd.SELECIONAR and self.quadro.alca is None else None
        if (sob := m.id if m is not None else "") != self.sob:
            self.sob = sob
            QToolTip.showText(ev.globalPosition().toPoint(), m.texto if m is not None else "", self.quadro)
            self.quadro.update()
        return False

    # --- desenho ------------------------------------------------------------------------------------------------------------
    def pintar(self, p) -> None:
        quadro, t = self.quadro, self.quadro._ponto_na_tela  # noqa: SLF001
        tela = quadro.rect().adjusted(-20, -20, 20, 20)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for m in sorted(self.visiveis(), key=lambda m: bool(m.soldas & quadro.selecao)):
            c = t(m.ponto)
            if tela.contains(c.toPoint()):
                escolhido = bool(m.soldas & quadro.selecao)
                pintar_mais(p, c, CORES.selecao_vista if escolhido else COR, BRACO_PX + (3.0 if escolhido else 2.0 if m.id == self.sob else 0.0), m.obra)


class ModoSoldar:
    """A parte da janela da vista de trabalho. Usa dela: edificio, selecao, os quadros, layers, usar, avisar e os executores."""

    def _montar_soldar(self) -> None:
        self.soldando = False                                 # escolhendo as peças
        self._ids_dos_simbolos: frozenset[str] = frozenset()

    def _reler_simbolos(self) -> None:
        marcas = ss.marcas(self.edificio)
        self._ids_dos_simbolos = frozenset(i for m in marcas for i in m.soldas) if not self.quadro.unifilar else frozenset()
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.simbolos.marcas, quadro.simbolos.sob = marcas, ""
            quadro.simbolos.ligados = not quadro.unifilar and (self.layers is None or self.layers.ligado("soldas"))

    def _largar_soldar(self) -> None:
        self.soldando = False

    # --- as peças ---------------------------------------------------------------------------------------------
    def soldar_escolhidas(self):
        """O botão «Soldar». Com as peças já escolhidas, abre a janela; sem elas, pede as peças e devolve None."""
        ids = self._soldaveis()
        self.usar(qd.SELECIONAR)
        if len(ids) > 1:
            return self._abrir_soldar(ids)
        self.soldando = True
        self.definir_selecao(ids)
        self.quadro.definir_ferramenta(qd.AJUSTE)             # escolhe peças, sem os nós
        self._dizer_as_pecas()
        return None

    def _dizer_as_pecas(self) -> None:
        todas = ps.pecas(self.edificio)
        nomes = [todas[i][1].nome for i in self._soldaveis()]
        falta = "clique em mais uma peça" if len(nomes) == 1 else "Enter segue, ou clique em mais peças"
        self.rotulo_instrucao.setText(f"Soldar: {', '.join(nomes[:6])}{'…' if len(nomes) > 6 else ''}. {falta[0].upper()}{falta[1:]}. Esc sai." if nomes else ESCOLHA_AS_PECAS)

    def _pecas_da_solda(self, ids: set) -> None:
        """O clique soma a peça; de novo nela, tira."""
        ids &= ps.pecas(self.edificio).keys()
        if not ids:
            self.avisar("Só perfis e chapas de aço se soldam.")
            return
        self.definir_selecao(self.selecao - ids if ids <= self.selecao else self.selecao | ids)
        self.elementoClicado.emit("", False)
        self._dizer_as_pecas()

    def _enter_da_solda(self) -> bool:
        if len(ids := self._soldaveis()) < 2:
            self.avisar("Escolha pelo menos duas peças de aço.")
        else:
            self.usar(qd.SELECIONAR)
            self._abrir_soldar(ids)
        return True

    def _abrir_soldar(self, ids):
        from estructo_ui.janelas.pecas_soldadas import JanelaSoldar
        self.definir_selecao(ids)
        janela = JanelaSoldar(self.edificio, ids, self._executar_e_avisar, self)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        janela.open()
        return janela

    # --- o símbolo --------------------------------------------------------------------------------------------------------
    def _simbolo_clicado(self, ident: str) -> None:
        m = next((m for m in self.quadro.simbolos.marcas if ident in m.soldas), None)
        if m is not None and ident in self.selecao:
            self.avisar(f"{m.texto}. Delete apaga a solda e separa as peças.")

    def _pecas_do_clique(self, ident: str) -> tuple[str, ...]:
        """As peças em que procurar o cordão clicado: a própria, ou as do conjunto quando o clique foi no símbolo."""
        return next((m.pecas for m in self.quadro.simbolos.marcas if ident in m.soldas), (ident,)) if ident else ()

    def _apagar_simbolos(self) -> bool:
        return self._executar_e_avisar(ss.separar(self.edificio, self.selecao))
