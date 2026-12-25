"""A vista do editor de desenho das peças metálicas (MET.30): a do editor de armaduras com o que a fabricação pede.

A corrente de cotas e a chamada se escolhem inteiras; a corrente tem um grip em cada ponto medido e um na linha; a prévia mostra a cota, o
símbolo ou a marca como vão ficar; o duplo clique e o botão direito levam às propriedades."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsPathItem

from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import projecao_metalica as pj
from estructo_ui.desenho2d.documento_vista import COR_SELECAO, Z_GRIP, VistaDocumento, caminho_da_primitiva


class VistaMetalica(VistaDocumento):
    propriedadesPedidas = Signal(str)            # duplo clique numa cota, solda, marca ou texto
    acaoPedida = Signal(str, str)                # do botão direito: (ação, id do objeto clicado)
    CORRENTE = "\x00corrente"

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
        if o.anotacao is not None and o.anotacao.tipo in ("Marca", "Solda") and len(o.anotacao.pontos) > 1:
            acoes.append(("Arrumar posição", pede("arrumar")))
        if ident in pj.vista_do_objeto(self.doc):
            acoes.append(("Mover vista", pede("Mover vista")))
        return [*acoes, ("Mover", pede("mover")), ("Copiar", pede("copiar")), ("Apagar", pede("apagar"))]

    # --- grips da corrente --------------------------------------------------------------------------------------------
    def _corrente_escolhida(self) -> cm.Corrente | None:
        if not self.selecionados:
            return None
        primeiro = self.selecionados[0]
        return cm.corrente_de(self.doc, primeiro) if set(cm.grupo_de(self.doc, primeiro)) == set(self.selecionados) else None

    def vertices_do_grip(self):
        c = self._corrente_escolhida()
        if c is None:
            return super().vertices_do_grip()
        n = (-c.direcao[1], c.direcao[0])
        base, fim = cm._esc(c.posicao, n), (cm._esc(c.pontos[0], c.direcao) + cm._esc(c.pontos[1], c.direcao)) / 2
        return self.CORRENTE, [*c.pontos, (c.direcao[0] * fim + n[0] * base, c.direcao[1] * fim + n[1] * base)]

    def _dif_do_grip(self, ident: str, k: int, ponto, **opcoes):
        if ident != self.CORRENTE:
            return super()._dif_do_grip(ident, k, ponto, **opcoes)
        c = self._corrente_escolhida()
        if c is None:
            raise cd.ComandoRecusado("escolha a corrente de cotas inteira")
        if k >= len(c.pontos):
            return cm.mover_linha(self.doc, c.ids[0], ponto)
        return cm.refazer(self.doc, [c], [ponto if i == k else q for i, q in enumerate(c.pontos)], descricao="Mover ponto da cota")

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
        if ident != self.CORRENTE or abs(pos.x() - inicio.x()) + abs(pos.y() - inicio.y()) < 4:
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
        """A corrente refeita continua escolhida: dá para arrastar outro grip em seguida."""
        era = self._corrente_escolhida() is not None
        feito = super().executar(pj.com_as_vistas_vivas(self.doc, dif))
        if feito and era and dif.apagados and dif.criados and self.ferramenta is None:
            self.selecionar([dif.criados[0].id])
        return feito
