"""Soldar com o clique no lugar da solda, e o + que fica nele (MET.25r, pedido do Eng. Rodrigo de 27/12/2026), como no Advance Steel.

`Simbolos` é a parte de cada quadro: desenha os símbolos, diz qual está sob o cursor e, durante o comando, acompanha o mouse com o + por vir.
`ModoSoldar` é a parte da janela: as peças, o ponto e a janela «Soldar peças»; e o Delete no símbolo, que separa as peças.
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
MARQUE_O_PONTO = "Soldar: clique no lugar da solda. O símbolo + fica nesse ponto. Esc sai."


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
        self.linhas: list | None = None               # os cordões possíveis, enquanto se pede o ponto
        self.previa: tuple | None = None              # onde o + vai ficar
        self.sob = ""
        self._visiveis = (None, None, [])

    # --- contas da vista --------------------------------------------------------------------------------------------------
    def projetar(self, ponto) -> tuple[float, float]:
        return self.quadro._ponto_na_tela(ponto).toTuple()  # noqa: SLF001

    def no_espaco(self, q, referencia) -> tuple:
        """O ponto da tela no plano paralelo a ela que passa pela referência."""
        camera = getattr(self.quadro, "camera", None)
        if camera is None:
            vista = self.quadro.conteudo.vista
            fundo = vista.no_plano(referencia)[2]
            return tuple(c + fundo * n for c, n in zip(vista.no_espaco(*self.quadro.no_plano(QPointF(*q))), vista.normal))
        (x, y), (direita, cima, _longe) = camera.na_tela(referencia), camera.base()
        return tuple(r + (q[0] - x) / camera.escala * d - (q[1] - y) / camera.escala * c for r, d, c in zip(referencia, direita, cima))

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
        if self.linhas is not None:
            if (ponto := self._ponto_em(q)) is not None:
                quadro.pontosMarcados.emit(qd.SOLDAR, [ponto])
            return True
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
        if self.linhas is not None:
            self.previa = self._ponto_em(q)
            self.quadro.update()
            return True
        m = ss.na_tela(self.visiveis(), self.projetar, q) if self.quadro.ferramenta == qd.SELECIONAR and self.quadro.alca is None else None
        if (sob := m.id if m is not None else "") != self.sob:
            self.sob = sob
            QToolTip.showText(ev.globalPosition().toPoint(), m.texto if m is not None else "", self.quadro)
            self.quadro.update()
        return False

    def _ponto_em(self, q) -> tuple | None:
        return ss.ponto_clicado(self.linhas, self.projetar, q, self.no_espaco)

    # --- o comando ----------------------------------------------------------------------------------------------------------
    def pedir(self, linhas) -> None:
        self.linhas, self.previa = linhas, None
        self.quadro.update()

    def largar(self) -> None:
        self.linhas = self.previa = None
        self.quadro.update()

    # --- desenho ------------------------------------------------------------------------------------------------------------
    def pintar(self, p) -> None:
        quadro, t = self.quadro, self.quadro._ponto_na_tela  # noqa: SLF001
        tela = quadro.rect().adjusted(-20, -20, 20, 20)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.linhas:
            p.setPen(QPen(QColor(COR), 3.0))
            for a, b in self.linhas:
                p.drawLine(t(a), t(b))
        for m in sorted(self.visiveis(), key=lambda m: bool(m.soldas & quadro.selecao)):
            c = t(m.ponto)
            if tela.contains(c.toPoint()):
                escolhido = bool(m.soldas & quadro.selecao)
                pintar_mais(p, c, CORES.selecao_vista if escolhido else COR, BRACO_PX + (3.0 if escolhido else 2.0 if m.id == self.sob else 0.0), m.obra)
        if self.previa is not None:
            pintar_mais(p, t(self.previa), COR, BRACO_PX + 3.0)


class ModoSoldar:
    """A parte da janela da vista de trabalho. Usa dela: edificio, selecao, os quadros, layers, usar, avisar e os executores."""

    def _montar_soldar(self) -> None:
        self.soldando = False                                 # escolhendo as peças
        self.janela_soldar = None
        self._ids_dos_simbolos: frozenset[str] = frozenset()

    def _reler_simbolos(self) -> None:
        marcas = ss.marcas(self.edificio)
        self._ids_dos_simbolos = frozenset(i for m in marcas for i in m.soldas)
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.simbolos.marcas, quadro.simbolos.sob = marcas, ""
            quadro.simbolos.ligados = self.layers is None or self.layers.ligado("soldas")

    def _largar_soldar(self) -> None:
        self.soldando = False
        for quadro in (self.quadro_plano, self.quadro_3d):
            quadro.simbolos.largar()

    # --- as peças e o ponto ---------------------------------------------------------------------------------------------
    def soldar_escolhidas(self) -> bool:
        """O botão «Soldar». Com as peças já escolhidas, pede o ponto na hora; sem elas, pede as peças. True se já pede o ponto."""
        ids = self._soldaveis()
        self.usar(qd.SELECIONAR)
        if len(ids) > 1:
            self._pedir_o_ponto(ids)
            return True
        self.soldando = True
        self.definir_selecao(ids)
        self.quadro.definir_ferramenta(qd.AJUSTE)             # escolhe peças, sem os nós
        self._dizer_as_pecas()
        return False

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
            self._pedir_o_ponto(ids)
        return True

    def _pedir_o_ponto(self, ids) -> None:
        self.definir_selecao(ids)
        linhas = ss.linhas_de_contato(self.edificio, ids)
        if not linhas:                                        # não se encostam: a janela avisa, e o lugar é o mais próximo entre elas
            m = ss.onde_ficaria(self.edificio, ids)
            linhas = [(m, m)] if m is not None else []
        if not linhas:
            self._abrir_soldar(ids, None)
            return
        self.quadro.definir_ferramenta(qd.SOLDAR)
        self.quadro.simbolos.pedir(linhas)
        self.quadro.setFocus()
        self.rotulo_instrucao.setText(MARQUE_O_PONTO)

    def _ponto_da_solda(self, ponto) -> None:
        """O ponto do clique ou da coordenada digitada. Na vista plana, a coordenada não tem a profundidade: vai ao cordão, como o clique."""
        s = self.quadro.simbolos
        if not self.em_3d and s.linhas and s.previa != ponto:
            ponto = ss.ponto_clicado(s.linhas, s.projetar, s.projetar(ponto), s.no_espaco)
        self._abrir_soldar(self._soldaveis(), ponto)

    def _abrir_soldar(self, ids, ponto):
        from estructo_ui.janelas.pecas_soldadas import JanelaSoldar
        self.usar(qd.SELECIONAR)
        quadro = self.quadro
        quadro.simbolos.previa = ponto                        # fica à vista enquanto se escolhe a solda
        quadro.update()
        self.janela_soldar = janela = JanelaSoldar(self.edificio, ids, self._executar_e_avisar, self, ponto)
        janela.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        def acabou(_r) -> None:
            self.janela_soldar = None
            quadro.simbolos.largar()
        janela.finished.connect(acabou)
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
