"""A vista do editor de desenho das peças metálicas (MET.30): a do editor de armaduras com o que a fabricação pede.

A corrente de cotas e a chamada se escolhem inteiras; a corrente tem um grip em cada ponto medido e um na linha; a tag e o símbolo de solda, também
os que a folha gerou, têm um em cada ponta, em cada dobra, no texto e no meio da linha, e o texto se arrasta de qualquer ponto dele; a prévia
mostra a cota, o símbolo ou a marca como vão ficar; o duplo clique e o botão direito levam às propriedades."""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsPathItem

from estructo.aplicacoes import metalica_editor as me
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import ferramentas_metalica as fm
from estructo.desenho import projecao_metalica as pj
from estructo.desenho import simbolos_metalica as sm
from estructo_ui.desenho2d.documento_vista import ARRASTO_MINIMO_PX, COR_SELECAO, Z_GRIP, VistaDocumento, caminho_da_primitiva


class VistaMetalica(VistaDocumento):
    propriedadesPedidas = Signal(str)            # duplo clique numa cota, solda, marca ou texto
    acaoPedida = Signal(str, str)                # do botão direito: (ação, id do objeto clicado)
    CORRENTE = "\x00corrente"
    CHAMADA = "\x00chamada"
    _pelo_texto = False
    _folga_do_arrasto = (0.0, 0.0)               # do cursor ao ponto do texto, quando se pega a tag pelo texto

    # --- seleção ------------------------------------------------------------------------------------------------------
    def selecionar(self, ids, somar: bool = False) -> None:
        super().selecionar(list(dict.fromkeys(j for i in ids for j in cm.grupo_de(self.doc, i))), somar)

    def _objeto(self, ident: str):
        return next((o for o in self.doc.objetos if o.id == ident), None) if ident else None

    def duplo_clique(self, pos) -> bool:
        if self.modo_plotagem or self.ferramenta is not None:
            return False
        ident = self.objeto_no_pixel(pos)
        o = self._objeto(ident)
        if o is None:
            return False
        if cd.e_titulo(self.doc, o):
            self.tituloDuploClique.emit(ident)
            return True
        if o.anotacao is None and not o.conjunto:
            return False
        self.selecionar([ident])
        self.propriedadesPedidas.emit(ident)
        return True

    def acoes_de_contexto(self, ident: str) -> list:
        o = self._objeto(ident)
        if o is None or self.modo_plotagem:
            return []
        if ident not in self.selecionados:
            self.selecionar([ident])

        def pede(acao: str):
            return lambda: self.acaoPedida.emit(acao, ident)
        acoes = []
        if o.anotacao is not None and o.anotacao.tipo != "Hachura" or o.conjunto.startswith(cm.MARCA):
            acoes.append(("Propriedades…", pede("propriedades")))
        if cm.corrente_de(self.doc, ident) is not None:
            acoes += [("Adicionar ponto", pede("Adicionar ponto à cota")), ("Remover ponto", pede("Remover ponto da cota")),
                      ("Mover linha de cota", pede("Mover linha de cota")), ("Combinar com outra", pede("Combinar cotas"))]
        chamada = fm.chamada_de(self.doc, ident)
        if chamada is not None and len((d := chamada[0].anotacao).pontos) > 1:
            if chamada[1] is None:
                acoes.append(("Arrumar posição", pede("arrumar")))
            acoes.append(("Adicionar seta", pede("Adicionar seta")))
            if sm.setas(d) > 1:
                acoes.append(("Tirar esta seta", pede("tirar_seta")))
            if sm.dobras(d):
                acoes.append(("Endireitar linha", pede("endireitar")))
        if ident in pj.vista_do_objeto(self.doc):
            acoes.append(("Mover vista", pede("Mover vista")))
        return [*acoes, ("Mover", pede("mover")), ("Copiar", pede("copiar")), ("Apagar", pede("apagar"))]

    # --- grips da corrente --------------------------------------------------------------------------------------------
    def _corrente_escolhida(self) -> cm.Corrente | None:
        if not self.selecionados:
            return None
        primeiro = self.selecionados[0]
        return cm.corrente_de(self.doc, primeiro) if set(cm.grupo_de(self.doc, primeiro)) == set(self.selecionados) else None

    def _chamada_escolhida(self) -> str:
        """O id de uma parte da tag ou da solda escolhida sozinha; vazio nos demais."""
        if not self.selecionados or fm.chamada_de(self.doc, self.selecionados[0]) is None:
            return ""
        primeiro = self.selecionados[0]
        return primeiro if set(cm.grupo_de(self.doc, primeiro)) == set(self.selecionados) else ""

    def vertices_do_grip(self):
        c = self._corrente_escolhida()
        if c is None:
            if ident := self._chamada_escolhida():
                return self.CHAMADA, fm.pontos_da_chamada(self.doc, ident)
            return super().vertices_do_grip()
        n = (-c.direcao[1], c.direcao[0])
        base, fim = cm._esc(c.posicao, n), (cm._esc(c.pontos[0], c.direcao) + cm._esc(c.pontos[1], c.direcao)) / 2
        return self.CORRENTE, [*c.pontos, (c.direcao[0] * fim + n[0] * base, c.direcao[1] * fim + n[1] * base)]

    def _dif_do_grip(self, ident: str, k: int, ponto, **opcoes):
        if ident == self.CHAMADA:
            if not (escolhida := self._chamada_escolhida()):
                raise cd.ComandoRecusado("escolha a tag inteira")
            dx, dy = self._folga_do_arrasto
            return fm.mover_da_chamada(self.doc, escolhida, k, (ponto[0] + dx, ponto[1] + dy))
        if ident != self.CORRENTE:
            return super()._dif_do_grip(ident, k, ponto, **opcoes)
        c = self._corrente_escolhida()
        if c is None:
            raise cd.ComandoRecusado("escolha a corrente de cotas inteira")
        if k >= len(c.pontos):
            return cm.mover_linha(self.doc, c.ids[0], ponto)
        return cm.refazer(self.doc, [c], [ponto if i == k else q for i, q in enumerate(c.pontos)], descricao="Mover ponto da cota")

    # --- a tag pelo texto ---------------------------------------------------------------------------------------------
    def _pega_pelo_texto(self, pos) -> bool:
        """O texto da tag sob o cursor: dá para arrastar sem mirar no grip. Um clique sem arrasto só escolhe."""
        ident = self.objeto_no_pixel(pos)
        achada = fm.chamada_de(self.doc, ident) if ident else None
        if achada is None or not any(o.id == ident for o in self.doc.editaveis()):
            return False
        d, p = achada[0].anotacao, self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        x0, y0, x1, y1 = me.caixa_da_marca(d, self.doc.escala / 1000.0)
        if len(d.pontos) < 2 or not (x0 <= p[0] <= x1 and y0 <= p[1] <= y1):
            return False
        self.selecionar([ident])
        self._arrasto_vertice = (self.CHAMADA, len(d.pontos) - 1, QPointF(pos))
        self._pelo_texto = True
        self._folga_do_arrasto = d.pontos[-1][0] - p[0], d.pontos[-1][1] - p[1]
        return True

    def clique_esquerdo(self, pos, somar: bool = False) -> None:
        livre = not (self.modo_plotagem or somar or self._grip_preso or self._escolha is not None or self.ferramenta is not None)
        if livre:
            self._folga_do_arrasto = (0.0, 0.0)
            no_grip = self.vertices_do_grip() is not None and self.indice_do_grip(pos, self.grips_vertice) is not None
            if not no_grip and self._pega_pelo_texto(pos):
                return
        super().clique_esquerdo(pos, somar)

    def soltar_esquerdo(self, pos) -> None:
        pelo_texto, arrasto = self._pelo_texto, self._arrasto_vertice
        self._pelo_texto = False
        if pelo_texto and arrasto is not None and abs(pos.x() - arrasto[2].x()) + abs(pos.y() - arrasto[2].y()) < ARRASTO_MINIMO_PX:
            self._arrasto_vertice = None                     # clicar no texto só escolhe a tag; o grip não fica preso ao cursor
            self._limpar_previa()
            return
        super().soltar_esquerdo(pos)

    # --- prévia -------------------------------------------------------------------------------------------------------
    def _desenhar_previa(self, objetos, cor: QColor, largura: float) -> None:
        caneta = QPen(cor, largura)
        caneta.setCosmetic(True)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        for o in objetos:
            if o.anotacao is not None:
                item = self.desenhar_anotacao(o.anotacao, cor)[1][0]
            elif o.primitiva is not None:
                item = QGraphicsPathItem(caminho_da_primitiva(o.primitiva))
                self.cena.addItem(item)
            else:
                continue
            item.setPen(caneta)
            item.setZValue(Z_GRIP - 1)
            self._itens_previa.append(item)

    def _mostrar_previa(self, cursor) -> None:
        super()._mostrar_previa(cursor)
        if hasattr(self.ferramenta, "objetos_da_previa"):
            self._desenhar_previa(self.ferramenta.objetos_da_previa(self.doc, (float(cursor[0]), float(cursor[1]))), QColor(COR_SELECAO), 1.3)

    def _mostrar_arrasto(self, pos) -> None:
        super()._mostrar_arrasto(pos)
        ident, k, inicio = self._arrasto_vertice
        if ident not in (self.CORRENTE, self.CHAMADA) or abs(pos.x() - inicio.x()) + abs(pos.y() - inicio.y()) < ARRASTO_MINIMO_PX:
            return
        try:
            dif = self._dif_do_grip(ident, k, self.ponto_do_cursor(pos)[0])
        except (cd.ComandoRecusado, ValueError):
            return
        self._desenhar_previa([e.objeto for e in dif.criados], QColor(COR_SELECAO), 1.5)
        ocultos = self.__dict__.setdefault("_ocultos_arrasto", [])
        for e in dif.apagados:
            item = self.itens.get(e.id)
            if item is not None and item.isVisible():
                item.setVisible(False)
                ocultos.append(item)

    def executar(self, dif) -> bool:
        """A corrente refeita e a tag da folha que virou editável continuam escolhidas: dá para arrastar outro grip em seguida."""
        era = self._corrente_escolhida() is not None or bool(self._chamada_escolhida())
        feito = super().executar(pj.com_as_vistas_vivas(self.doc, dif))
        if feito and era and dif.apagados and dif.criados and self.ferramenta is None:
            self.selecionar([dif.criados[0].id])
        return feito
