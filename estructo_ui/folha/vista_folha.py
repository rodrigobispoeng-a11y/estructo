"""Editor de folhas (P.7c, D-262 e D-263): a folha da lista de emissão com o papel, a moldura, o carimbo provisório,
as áreas reservadas e as vistas vivas dos documentos do projeto.

A cena fica em mm de papel (y para cima, como a folha). Cada vista desenha o documento na escala dela, pela
conversão de `estructo.desenho.folha`; mudar o documento redesenha a folha. Clique seleciona a vista, arrastar com o
botão esquerdo move (um comando `mover_vista` ao soltar), Delete apaga a vista e o duplo clique pede para abrir o
documento. Como no editor de armaduras: roda dá zoom, arrastar com a roda pressionada faz o Pan e dois cliques na roda
enquadram a folha inteira (pedido de 25/11/2026). Toda mudança passa pelos comandos de domínio (PLANEJAMENTO 10.1): a aba só chama `executar`.
"""
from __future__ import annotations

import os
from html import escape

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import (
    QComboBox, QDialog, QGraphicsPathItem, QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView,
    QHBoxLayout,
    QBoxLayout, QFrame, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from estructo.desenho import carimbo as cb
from estructo.desenho import folha as fl
from estructo.desenho import planta_folha as plf
from estructo_ui.desenho2d.documento_vista import caminho_da_primitiva
from estructo_ui.desenho2d.vista import CanvasDesenho2D, VistaDesenho2D
from estructo_ui.tema.qt import familia_da_folha

COR_PAPEL, COR_FORA = "#FFFFFF", "#D9DEDC"
COR_FUNDO_FOLHA = "#8C8C8C"     # 07/12/2026 (Eng. Rodrigo): o fundo em cinza médio, só o papel em branco
COR_MOLDURA, COR_CARIMBO, COR_RESERVA = "#000000", "#202D29", "#8A9590"
COR_VISTA, COR_SELECAO, COR_DOC = "#28604D", "#2F80ED", "#1F2A26"
COR_GUIA = "#E0457B"
# 07/12/2026 (pedido do Eng. Rodrigo): a nomenclatura da folha como marca d'água na tela, clara, por baixo dos
# desenhos; não se seleciona e não sai no DXF nem no PDF (a emissão não passa pela cena)
COR_MARCA_DAGUA = "#DCE5E1"
COR_MANUAL = "#D11A1A"          # CB.1 (19/12/2026): dado do carimbo escrito à mão (só na tela; a impressão sai preta)
COR_CONFLITO = "#D11A1A"        # quadro da vista em conflito (fora, sobreposta ou no carimbo): trava salvar e emitir            # linhas auxiliares de alinhamento (pedido de 25/11/2026)
TOLERANCIA_ALINHAR_PX = 8.0     # distância na tela em que o desenho movido encosta no alinhamento dos vizinhos
ARRASTO_MINIMO_PX = 3.0


def _pintar(item, cor: QColor) -> None:
    """Todas as linhas, textos e preenchimentos do desenho na cor dada (o detalhe em conflito, em vermelho)."""
    from PySide6.QtWidgets import QAbstractGraphicsShapeItem, QGraphicsLineItem
    for filho in [item, *item.childItems()]:
        if isinstance(filho, (QAbstractGraphicsShapeItem, QGraphicsLineItem)):
            caneta = filho.pen()
            caneta.setColor(cor)
            filho.setPen(caneta)
        if isinstance(filho, QAbstractGraphicsShapeItem) and filho.brush().style() != Qt.BrushStyle.NoBrush:
            pincel = filho.brush()
            pincel.setColor(cor)
            filho.setBrush(pincel)


class _CanvasFolha(CanvasDesenho2D):
    def __init__(self, dona) -> None:
        super().__init__(dona)
        # GD.12 (14/12/2026): a folha pinta só a região que mudou (mover um detalhe, o fantasma do Mover, a seleção);
        # a folha inteira (20–40 ms na OBRA-3 a cada quadro) só no zoom e no arrasto. Mesmo desenho: o Qt alarga a
        # região de cada item pela suavização
        if os.environ.get("ESTRUCTO_FOLHA_PINTURA_INTEIRA") != "1":
            self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)

    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if evento.button() == Qt.MouseButton.LeftButton and self.dona.em_chamada():    # 04/12/2026
            self.dona.clique_chamada(self.mapToScene(evento.position().toPoint()))
            evento.accept()
            return
        if evento.button() == Qt.MouseButton.LeftButton and self.dona.movendo():
            self.dona.colocar(self.mapToScene(evento.position().toPoint()))
            evento.accept()
            return
        if evento.button() == Qt.MouseButton.LeftButton:
            self.dona.pressionar(self.mapToScene(evento.position().toPoint()), evento.position(),
                                 somar=bool(evento.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            evento.accept()
            return
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self.dona.em_chamada() and self._arrasto is None:
            self.dona.esticar_chamada(self.mapToScene(evento.position().toPoint()))
        if self.dona.movendo() and self._arrasto is None:
            self.dona.seguir(self.mapToScene(evento.position().toPoint()))
        if self.dona.arrastando():
            self.dona.arrastar_vista(self.mapToScene(evento.position().toPoint()), evento.position())
            evento.accept()
            return
        if self.dona.na_caixa():
            self.dona.esticar_caixa(self.mapToScene(evento.position().toPoint()))
            evento.accept()
            return
        super().mouseMoveEvent(evento)

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            self.dona.soltar(self.mapToScene(evento.position().toPoint()))
            evento.accept()
            return
        super().mouseReleaseEvent(evento)

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.LeftButton:
            self.dona.duplo_clique(self.mapToScene(evento.position().toPoint()))
            evento.accept()
            return
        super().mouseDoubleClickEvent(evento)

    # P.7c2: o detalhe arrastado da árvore (lista da pasta) entra na folha onde for solto
    def _id_do_detalhe(self, evento) -> str:
        from estructo_ui.navegador import MIME_DETALHE
        dados = evento.mimeData()
        return bytes(dados.data(MIME_DETALHE)).decode() if dados.hasFormat(MIME_DETALHE) else ""

    def dragEnterEvent(self, evento) -> None:  # noqa: N802
        if self.dona.aceita_detalhe(self._id_do_detalhe(evento)):
            evento.acceptProposedAction()
        else:
            evento.ignore()

    def dragMoveEvent(self, evento) -> None:  # noqa: N802
        self.dragEnterEvent(evento)

    def dropEvent(self, evento) -> None:  # noqa: N802
        ref = self._id_do_detalhe(evento)
        if self.dona.aceita_detalhe(ref):
            self.dona.inserir_detalhe(ref, self.mapToScene(evento.position().toPoint()))
            evento.acceptProposedAction()
        else:
            evento.ignore()

    def contextMenuEvent(self, evento) -> None:  # noqa: N802
        if self.dona.em_chamada():                   # botão direito no meio da chamada: cancela (como o Esc)
            self.dona.cancelar_chamada()
            evento.accept()
            return
        menu = self.dona.menu_da_vista(self.mapToScene(evento.pos()))
        if menu is not None:
            menu.exec(evento.globalPos())
        evento.accept()

    def keyPressEvent(self, evento) -> None:  # noqa: N802
        if evento.key() == Qt.Key.Key_Escape and self.dona.em_chamada():
            self.dona.cancelar_chamada()
            evento.accept()
            return
        if evento.key() == Qt.Key.Key_Escape and self.dona.movendo():
            self.dona.cancelar_movimento()
            evento.accept()
            return
        if evento.key() == Qt.Key.Key_Escape and (self.dona.selecionadas or self.dona.na_caixa()):
            self.dona.cancelar_caixa()
            self.dona.selecionar_vistas([])          # Esc limpa a seleção, como no modelador
            evento.accept()
            return
        if evento.key() == Qt.Key.Key_Delete:
            self.dona.apagar_selecionada()
            evento.accept()
            return
        super().keyPressEvent(evento)


def _assinatura_da_relacao(d) -> tuple | None:
    """EM.10: o que a cena desenha da relação do aço (`VistaFolha._desenhar_relacao`): pontos das linhas e, dos
    textos, o texto, o ponto e a altura (o id de cada texto é novo a cada conta)."""
    if d is None:
        return None
    return (tuple(tuple(map(tuple, l.pontos)) for l in d.linhas),
            tuple((t.texto, tuple(map(tuple, t.pontos)), t.altura_texto) for t in d.textos))


class VistaFolha(VistaDesenho2D):
    """A folha desenhada. `executar(diferenca) -> bool` é quem aplica os comandos (a janela principal, pelo
    desfazer dela; nos testes, um `Historico`)."""

    abrirDocumento = Signal(str)          # id do documento da vista que levou duplo clique
    selecaoMudou = Signal(str)            # id da vista selecionada ("" = nenhuma)
    folhaMudou = Signal()                 # a folha foi redesenhada (avisos novos)
    mensagem = Signal(str)                # a dica do comando em curso (chamada de detalhe); "" = nenhuma
    modo_plotagem = True                  # papel: sem grade e sem os eixos da origem
    grade_ligada = False

    def fundo_pintado(self) -> QColor:
        """07/12/2026 (Eng. Rodrigo): fora do papel, cinza médio; só a folha fica branca."""
        return QColor(COR_FUNDO_FOLHA)

    def __init__(self, projeto, edificio, folha_id: str, executar, parent=None) -> None:
        super().__init__(parent)
        self.projeto, self.edificio, self.folha_id = projeto, edificio, folha_id
        self.executar = executar
        self.cena = QGraphicsScene(self)
        self.cena.setSceneRect(-2000.0, -2000.0, 6000.0, 6000.0)
        self.canvas = _CanvasFolha(self)
        self.canvas.setScene(self.cena)
        self.canvas.setAcceptDrops(True)        # P.7c2: detalhe arrastado da árvore
        QVBoxLayout(self).addWidget(self.canvas)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.selecionada = ""              # a vista principal da seleção (escala, propriedades, menu)
        self.selecionadas: list[str] = []  # 04/12/2026: a seleção toda (caixa de seleção, Shift soma)
        self._caixa = None                 # caixa de seleção em curso: (ponto inicial, item do retângulo, somar)
        self.itens_vista: dict[str, QGraphicsRectItem] = {}
        self.itens_nome: dict[str, QGraphicsSimpleTextItem] = {}
        self._em_conflito: set = set()
        self._grupos: dict = {}            # desenho de cada documento já convertido para o Qt (reaproveitado)
        self._pressao = None               # (vista_id, ponto da cena no pressionar, pixel)
        self._caixas_do_arrasto: dict | None = None    # {vista: caixa no papel} do arrasto em andamento
        self._movimento = None             # «Mover» do menu: (vista_id, ponto base, _)
        self.trocar_escala_da_vista = None      # 04/12/2026: «Escala…» do menu (a aba põe o trocar_escala dela)
        self.trocar_largura_da_vista = None     # 07/12/2026: «Largura do corte…» (a aba põe o trocar_largura_corte)
        self._chamada = None               # 04/12/2026, chamada de detalhe em curso: [vista_id, 1º canto, retângulo]
        # CB.1: `gravar_carimbo(folha_id, manuais) -> bool` grava os dados do carimbo editados à mão (a janela
        # principal, no desfazer da lista de emissão); sem ele, vão direto na folha (testes)
        self.gravar_carimbo = None
        self._deslocamento = (0.0, 0.0)
        self.marca_dagua: list = []        # 07/12/2026: os dois textos da marca d'água (só na tela)
        self.redesenhar()

    # --- dados ------------------------------------------------------------------------------------------------------
    @property
    def folha(self):
        return next((f for f in self.edificio.folhas if f.id == self.folha_id), None)

    @property
    def criterios(self):
        return getattr(self.projeto, "criterios_pranchas", None)

    def papel(self):
        return fl.papel_da_folha(self.folha, self.criterios)

    def _documentos(self) -> dict:
        return fl.documentos_por_id(self.edificio)

    def vistas(self) -> list:
        return fl.vistas_da_folha(self.edificio, self.folha_id)

    def conflitos(self) -> list[str]:
        """Pedido de 25/11/2026: o que trava salvar e emitir a folha (desenho fora, sobreposto ou no carimbo)."""
        return fl.conflitos_da_folha(self.edificio, self.folha, self.criterios) if self.folha is not None else []

    def avisos(self) -> list[str]:
        return fl.problemas_da_folha(self.edificio, self.folha, self.criterios) if self.folha is not None else []

    def _caixa_total(self):
        p = self.papel()
        return (0.0, 0.0, p.largura, p.altura)

    # --- desenho ----------------------------------------------------------------------------------------------------
    @fl.com_memoria      # E1 (11/12/2026): caixas dos documentos e relação do aço contadas uma vez
    def redesenhar(self) -> None:
        """A folha na cena. EM.10 (13/12/2026): quando só mudou a posição, a origem, a escala ou o recorte de vistas
        (mover, desfazer o mover), os itens que já estão na cena ficam e só essas vistas andam (`_no_lugar`); o
        resto (papel, carimbo, template, marca d'água, tarja, relação) é o mesmo e não se refaz. Qualquer outra
        mudança (vista nova ou apagada, documento, conflito, nome, carimbo) redesenha tudo, como antes. A cena sai
        igual nos dois caminhos: os itens ficam na mesma ordem."""
        self._caixas_do_arrasto = None
        self.redesenhos = getattr(self, "redesenhos", 0) + 1
        self._dados_carimbo = None
        try:
            plano = self._plano_da_folha()
            if plano is not None and self._no_lugar(plano):
                self._dados_carimbo = None
                self.folhaMudou.emit()
                return
            self._redesenhar_tudo(plano)
        finally:
            self._dados_carimbo = None

    def _plano_da_folha(self):
        """(o que vale para a folha inteira, [(vista, documento, caixa, chave do desenho, conflito)]); None sem a folha
        ou se algo não se pode comparar. A parte fixa: papel, dados do carimbo, critérios, moldes do template e da
        tarja, marca d'água e relação do aço."""
        folha = self.folha
        if folha is None:
            return None
        try:
            from estructo.desenho import relacao_prancha as rp
            from estructo.desenho import tarja_liberacao as tl
            from estructo.desenho import template_escritorio as te
            from estructo_ui.folha import desenho_vista as dv
            criterios = self.criterios
            p = self.papel()
            dados = self._dados_do_carimbo(folha)
            template = tarja = None
            if te.disponivel(criterios):
                dv.grupo_do_carimbo(so_molde=True)
                template = dv._MOLDES_FIXOS.get("carimbo")
            vai_tarja = tl.vai_na_folha(folha, criterios)
            if vai_tarja:
                dv.grupo_da_tarja(so_molde=True)
                tarja = dv._MOLDES_FIXOS.get("tarja")
            relacao = rp.desenho(self.edificio, folha, criterios)
            em_conflito = set(fl.vistas_em_conflito(self.edificio, folha, criterios))
            docs = self._documentos()
            vistas = []
            for v in self.vistas():
                doc = docs.get(v.documento_id)
                caixa = fl.caixa_no_papel(v, doc) if doc is not None else None
                if caixa is None:
                    continue
                conflito = v.id in em_conflito
                try:
                    chave = (dv.chave_do_documento(doc, criterios, self.edificio), conflito, v.id, v.escala,
                             self._cinzas())
                except Exception:  # noqa: BLE001 (sem chave, desenha de novo)
                    chave = None
                vistas.append((v, doc, caixa, chave, conflito))
            fixo = (p, repr(criterios), dados, folha.revisao, folha.rotulo_revisao, template, vai_tarja, tarja,
                    _assinatura_da_relacao(relacao), frozenset(em_conflito))
        except Exception:  # noqa: BLE001 (o caminho de sempre)
            return None
        return fixo, vistas

    def _no_lugar(self, plano) -> bool:
        """EM.10: só reposiciona as vistas que andaram, se tudo o mais na folha é o mesmo do último desenho."""
        anterior = getattr(self, "_desenhado", None)
        fixo, vistas = plano
        if anterior is None or anterior[0] != fixo or len(anterior[1]) != len(vistas):
            return False
        registros = anterior[1]
        for (vid, chave, nome, conflito, _geo, item, _q, mexe), (v, _doc, _c, chave_n, conflito_n) in zip(registros,
                                                                                                         vistas):
            if vid != v.id or chave is None or chave != chave_n or nome != v.nome or conflito != conflito_n:
                return False
            if item is None or self._grupos.get(chave) is not item or (not mexe and _geo != self._geometria(v)):
                return False
            if v.recorte and item.parentItem() is None:
                return False
        borracha = (getattr(self, "_chamada", None) or [None, None, None])[2]
        self._limpar_guias()
        if self._caixa is not None:
            self.cancelar_caixa()
        novos = []
        for registro, (v, _doc, caixa, _ch, _cf) in zip(registros, vistas):
            vid, chave, nome, conflito, geo, item, quadro, mexe = registro
            geo_n = self._geometria(v)
            ret, rotulo = self.itens_vista.get(vid), self.itens_nome.get(vid)
            if ret is not None:
                ret.setPos(0.0, 0.0)            # a prévia do arrasto anda com o quadro (`setPos`): volta ao lugar
            if geo_n != geo:
                k = 1000.0 / v.escala
                s = 1.0 / v.escala
                item.setTransform(QTransform(s, 0.0, 0.0, s, v.posicao[0] - v.origem[0] * k,
                                             v.posicao[1] - v.origem[1] * k))
                if v.recorte:
                    a, b = fl.para_papel(v, v.recorte[:2]), fl.para_papel(v, v.recorte[2:])
                    quadro.setRect(QRectF(QPointF(*a), QPointF(*b)).normalized())
                if ret is not None:
                    ret.setRect(QRectF(caixa[0], caixa[1], caixa[2] - caixa[0], caixa[3] - caixa[1]))
                if rotulo is not None:
                    self._posicionar_texto(rotulo, caixa[0], caixa[1] - 5.0, 3.0)
            novos.append((vid, chave, nome, conflito, geo_n, item, quadro, mexe))
        if borracha is not None and borracha.scene() is not self.cena:
            self.cena.addItem(borracha)
        self._desenhado = (fixo, novos)
        self._em_conflito = set(fixo[-1])
        self._depois_das_vistas([v.id for v, *_ in vistas])
        return True

    @staticmethod
    def _geometria(v) -> tuple:
        return (tuple(v.posicao), tuple(v.origem), v.escala, tuple(v.recorte) if v.recorte else None)

    def _depois_das_vistas(self, existentes) -> None:
        existentes = set(existentes)
        self.selecionadas = [x for x in self.selecionadas if x in existentes]
        if self.selecionada and self.selecionada not in existentes:
            self.selecionada = ""
        if self.selecionada and self.selecionada not in self.selecionadas:
            self.selecionadas.append(self.selecionada)
        for vid in existentes:
            self._estilo_da_vista(vid)

    def _dados_do_carimbo(self, folha) -> dict:
        """Os dados do carimbo da folha uma vez por desenho (o carimbo e a marca d'água leem os mesmos)."""
        if getattr(self, "_dados_carimbo", None) is None:
            self._dados_carimbo = cb.dados_do_carimbo(self.projeto, self.edificio, folha, self.criterios)
        return self._dados_carimbo

    def _redesenhar_tudo(self, plano=None) -> None:
        self._desenhado = None
        self._guias = []
        self._caixa = None
        # 04/12/2026 (fluidez): os desenhos dos documentos já convertidos saem da cena antes do clear e voltam no
        # redesenho; converter o DXF da planta de fôrmas em itens do Qt levava ~0,7 s a cada clique ou movimento
        for item in self._grupos.values():
            if item.parentItem() is not None:
                item.setParentItem(None)
            if item.scene() is self.cena:
                self.cena.removeItem(item)
        borracha = (getattr(self, "_chamada", None) or [None, None, None])[2]
        if borracha is not None and borracha.scene() is self.cena:     # o retângulo da chamada em curso fica
            self.cena.removeItem(borracha)
        self.cena.clear()
        if borracha is not None:
            self.cena.addItem(borracha)
        self.itens_vista = {}
        self.itens_nome = {}
        folha = self.folha
        if folha is None:
            return
        p = self.papel()
        papel = self.cena.addRect(QRectF(0.0, 0.0, p.largura, p.altura), QPen(QColor(COR_FORA), 0),
                                  QBrush(QColor(COR_PAPEL)))
        papel.setZValue(-10)
        m = p.moldura
        moldura = QPen(QColor(COR_MOLDURA), 0.5)
        self.cena.addRect(QRectF(m[0], m[1], m[2] - m[0], m[3] - m[1]), moldura)
        for nome, r in (p.reservas or {}).items():
            caneta = QPen(QColor(COR_RESERVA), 0)
            caneta.setStyle(Qt.PenStyle.DashLine)
            self.cena.addRect(QRectF(r[0], r[1], r[2] - r[0], r[3] - r[1]), caneta)
            self._texto(f"{fl.NOMES_RESERVAS[nome].capitalize()} (reservado)", r[0] + 2.0, r[3] - 6.0, 3.5,
                        COR_RESERVA)
        for e in cb.desenhar(p, self._dados_do_carimbo(folha), self.criterios):
            if e.tipo == "linha":
                self.cena.addLine(e.pontos[0][0], e.pontos[0][1], e.pontos[1][0], e.pontos[1][1],
                                  QPen(QColor(COR_CARIMBO), 0))
            elif e.tipo == "faixa":                 # P.7m5: a faixa «PROJETO ESTRUTURAL» em cinza, como no PDF
                from PySide6.QtGui import QPolygonF
                from PySide6.QtCore import QPointF
                cor = QColor((self.criterios.cor_faixa_pdf if self.criterios else "#A9A9A9"))
                self.cena.addPolygon(QPolygonF([QPointF(x, y) for x, y in e.pontos]), QPen(cor, 0), QBrush(cor))
            else:
                self._texto(e.texto, e.pontos[0][0], e.pontos[0][1], e.altura,
                            COR_RESERVA if e.rotulo else COR_MANUAL if e.manual else COR_CARIMBO)
        self._desenhar_template(p)
        self._desenhar_marca_dagua(folha, p)
        self._desenhar_tarja(folha, p)
        self._desenhar_relacao(folha)
        docs = self._documentos()
        em_conflito = fl.vistas_em_conflito(self.edificio, folha, self.criterios)
        self._em_conflito = set(em_conflito)
        existentes = {v.id for v in self.vistas()}
        self._grupos = {k: g for k, g in self._grupos.items() if k[2] in existentes}
        self.selecionadas = [x for x in self.selecionadas if x in existentes]
        if self.selecionada and self.selecionada not in existentes:
            self.selecionada = ""
        if self.selecionada and self.selecionada not in self.selecionadas:
            self.selecionadas.append(self.selecionada)
        registros = []
        for v in self.vistas():
            doc = docs.get(v.documento_id)
            caixa = fl.caixa_no_papel(v, doc) if doc is not None else None
            if caixa is None:
                continue
            item, quadro, chave = self._desenhar_documento(v, doc, conflito=v.id in em_conflito)
            ret = QGraphicsRectItem(QRectF(caixa[0], caixa[1], caixa[2] - caixa[0], caixa[3] - caixa[1]))
            ret.setData(0, v.id)
            ret.setZValue(5)
            self.cena.addItem(ret)
            self.itens_vista[v.id] = ret
            self.itens_nome[v.id] = self._texto(v.nome, caixa[0], caixa[1] - 5.0, 3.0, COR_VISTA)
            self._estilo_da_vista(v.id)
            # EM.10: o que o próximo desenho precisa para só mover esta vista (o desenho do Qt é o guardado da chave)
            registros.append((v.id, chave, v.nome, v.id in em_conflito, self._geometria(v), item, quadro,
                              chave is not None and item is not None))
        if plano is not None and len(registros) == len(plano[1]):
            self._desenhado = (plano[0], registros)
        self.folhaMudou.emit()

    def _estilo_da_vista(self, vista_id: str) -> None:
        """Quadro e nome da vista pela seleção e pelo conflito (sem redesenhar a folha)."""
        ret, nome = self.itens_vista.get(vista_id), self.itens_nome.get(vista_id)
        selecionada = vista_id in self.selecionadas or vista_id == self.selecionada
        conflito = vista_id in self._em_conflito
        cor = COR_CONFLITO if conflito else (COR_SELECAO if selecionada else COR_VISTA)
        if ret is not None:
            caneta = QPen(QColor(cor), 0)
            if not selecionada and not conflito:
                caneta.setStyle(Qt.PenStyle.DotLine)
            ret.setPen(caneta)
        if nome is not None:
            nome.setBrush(QBrush(QColor(COR_SELECAO if selecionada else COR_VISTA)))

    def _desenhar_relacao(self, folha) -> None:
        """P.7d: a relação e o resumo do aço da folha (mm de papel); o texto vem com o ponto no meio da base."""
        from estructo.desenho import relacao_prancha as rp
        d = rp.desenho(self.edificio, folha, self.criterios)
        if d is None:
            return
        for l in d.linhas:
            a, b = l.pontos[0], l.pontos[-1]
            self.cena.addLine(a[0], a[1], b[0], b[1], QPen(QColor(COR_CARIMBO), 0))
        for t in d.textos:
            item = self._texto(t.texto, t.pontos[0][0], t.pontos[0][1], t.altura_texto, COR_CARIMBO)
            k = t.altura_texto / 72.0
            item.moveBy(-item.boundingRect().width() * k / 2, 0.0)

    def _texto(self, texto: str, x: float, y: float, altura: float, cor: str) -> QGraphicsSimpleTextItem:
        """Texto com a base em (x, y) mm e `altura` mm de papel (a cena tem o y para cima: o texto se desvira)."""
        item = QGraphicsSimpleTextItem(texto)
        fonte = QFont(familia_da_folha())
        fonte.setPixelSize(100)
        item.setFont(fonte)
        item.setBrush(QBrush(QColor(cor)))
        k = altura / 72.0                   # a altura das maiúsculas da fonte de 100 px é perto de 72 px
        item.setTransform(QTransform().scale(k, -k))
        self._posicionar_texto(item, x, y, altura)
        self.cena.addItem(item)
        return item

    @staticmethod
    def _posicionar_texto(item, x: float, y: float, altura: float) -> None:
        item.setPos(x, y + item.boundingRect().height() * (altura / 72.0) * 0.78)

    def textos_da_marca_dagua(self, folha) -> tuple[str, str]:
        """(número e código, tipo e título) da folha: «FOLHA 05/24 · EST-PE-TER-05 · R00» e «Planta de fôrmas —
        Térreo» (o título completo do carimbo, as duas linhas numa)."""
        dados = self._dados_carimbo if getattr(self, "_dados_carimbo", None) is not None and folha is self.folha \
            else cb.dados_do_carimbo(self.projeto, self.edificio, folha, self.criterios)
        revisao = folha.rotulo_revisao if folha.revisao >= 0 else "não emitida"
        titulo = " — ".join(x for x in dados["titulo"] if x)
        return f"FOLHA {dados['folha'].replace('/', ' / ')}   ·   {dados['codigo']}   ·   {revisao}", titulo

    def _desenhar_marca_dagua(self, folha, p) -> None:
        """A marca d'água no meio da área útil: duas linhas, a de cima com 70 % da largura da moldura."""
        from PySide6.QtWidgets import QGraphicsItem
        try:
            linhas = self.textos_da_marca_dagua(folha)
        except Exception:  # noqa: BLE001 (sem a marca, a folha continua de pé)
            return
        m = p.moldura
        largura = (m[2] - m[0]) * 0.70
        self.marca_dagua = []
        cy = (m[1] + m[3]) / 2
        for i, texto in enumerate(linhas):
            fonte = QFont(familia_da_folha())
            fonte.setPixelSize(100)
            fonte.setBold(i == 0)
            item = QGraphicsSimpleTextItem(texto)
            item.setFont(fonte)
            item.setBrush(QBrush(QColor(COR_MARCA_DAGUA)))
            r = item.boundingRect()
            k = largura / max(r.width(), 1e-9) * (1.0 if i == 0 else 0.75)
            k = min(k, (m[3] - m[1]) * (0.09 if i == 0 else 0.06) / max(r.height(), 1e-9))
            item.setTransform(QTransform().scale(k, -k))
            y = cy + (r.height() * k * 1.15 if i == 0 else -r.height() * k * 0.15)
            item.setPos((m[0] + m[2]) / 2 - r.width() * k / 2, y)
            item.setZValue(-9)              # sobre o papel, por baixo da moldura, do carimbo e dos desenhos
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, False)
            item.setData(1, "marca_dagua")
            self.cena.addItem(item)
            self.marca_dagua.append(item)

    def _desenhar_template(self, p) -> None:
        """07/12/2026: o carimbo do template particular do escritório (quadros, logotipo, rótulos e revisões)."""
        from estructo.desenho import carimbo as cb
        from estructo.desenho import template_escritorio as te
        if p.faixa or not te.disponivel(self.criterios):
            return
        try:
            from estructo_ui.folha.desenho_vista import grupo_do_carimbo
            grupo = grupo_do_carimbo()
        except Exception:  # noqa: BLE001 (sem o template, a folha continua de pé)
            grupo = None
        if grupo is None:
            return
        x0, y0, x1, _ = p.carimbo
        k = (x1 - x0) / cb.LARGURA_ESCRITORIO
        grupo.setTransform(QTransform(k, 0.0, 0.0, k, x0, y0))
        grupo.setZValue(1)
        self.cena.addItem(grupo)

    def _desenhar_tarja(self, folha, p) -> None:
        """25/11/2026: a tarja «PROJETO NÃO LIBERADO PARA EXECUÇÃO!» sobre o carimbo até «Liberado para obra»."""
        from estructo.desenho import tarja_liberacao as tl
        self.tarja = None
        if not tl.vai_na_folha(folha, self.criterios):
            return
        try:
            from estructo_ui.folha.desenho_vista import grupo_da_tarja
            grupo = grupo_da_tarja()
        except Exception:  # noqa: BLE001 (sem a tarja, a folha continua de pé)
            grupo = None
        if grupo is None:
            return
        x0, y0, x1, _ = tl.retangulo(p, self.criterios)
        k = (x1 - x0) / tl.LARGURA
        grupo.setTransform(QTransform(k, 0.0, 0.0, k, x0, y0))
        grupo.setZValue(5)
        self.cena.addItem(grupo)
        self.tarja = grupo

    def _desenhar_documento(self, v, doc, conflito: bool = False):
        """P.7c2: o desenho do documento como sai na folha (o DXF da vista, com textos, cotas, ferros, hachuras e
        tabelas, `desenho_vista`), levado ao papel: p_papel = posição + (p − origem) × 1000 / N. Sem o desenho do
        ezdxf (erro), as primitivas e os eixos dos ferros, como na P.7c1. Devolve (desenho guardado, quadro do recorte,
        chave) para o EM.10 mover a vista sem redesenhar; (None, None, chave) no desenho simples."""
        k = 1000.0 / v.escala
        t = QTransform(k, 0.0, 0.0, k, v.posicao[0] - v.origem[0] * k, v.posicao[1] - v.origem[1] * k)
        item = None
        from estructo_ui.folha import desenho_vista as dv
        try:
            chave = (dv.chave_do_documento(doc, self.criterios, self.edificio), conflito, v.id, v.escala,
                     self._cinzas())
        except Exception:  # noqa: BLE001 (sem chave, desenha de novo)
            chave = None
        if chave is not None and chave in self._grupos:
            item = self._grupos[chave]
        else:
            try:
                # 13/12/2026 (Eng. Rodrigo): cores e espessuras como saem no PDF
                item = dv.grupo_do_documento(doc, self.criterios, edificio=self.edificio, escala=v.escala,
                                             cinzas=self._cinzas())
            except Exception:  # noqa: BLE001 (a folha continua de pé com o desenho simples)
                item = None
            if item is not None and chave is not None:
                if conflito:                    # pedido de 25/11/2026: o detalhe em conflito fica todo em vermelho
                    _pintar(item, QColor(COR_CONFLITO))
                for velha in [c for c in self._grupos if c[2] == v.id]:      # a versão anterior desta vista sai
                    del self._grupos[velha]
                self._grupos[chave] = item
        guardado = item
        if item is not None:
            s = 1.0 / v.escala                                  # mm do modelo → mm de papel
            item.setTransform(QTransform(s, 0.0, 0.0, s, v.posicao[0] - v.origem[0] * k, v.posicao[1] - v.origem[1] * k))
        else:
            caminho = QPainterPath()
            from estructo.desenho import documento as dd
            for o in getattr(fl.na_folha(doc, self.criterios), "objetos", []):
                prim = dd.geometria(o)
                if prim is not None and prim.pontos:
                    caminho_da_primitiva(prim, caminho)
            if caminho.isEmpty():
                return None, None, chave
            item = QGraphicsPathItem(t.map(caminho))
            item.setPen(QPen(QColor(COR_DOC), 0))
        if conflito and chave is None:      # pedido de 25/11/2026: o detalhe em conflito fica todo em vermelho
            _pintar(item, QColor(COR_CONFLITO))
        if v.recorte:                       # o recorte limita o que aparece: um quadro que corta os filhos
            a, b = fl.para_papel(v, v.recorte[:2]), fl.para_papel(v, v.recorte[2:])
            quadro = QGraphicsRectItem(QRectF(QPointF(*a), QPointF(*b)).normalized())
            quadro.setPen(QPen(Qt.PenStyle.NoPen))
            quadro.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemClipsChildrenToShape, True)
            item.setParentItem(quadro)
            self.cena.addItem(quadro)
            return guardado, quadro, chave
        self.cena.addItem(item)
        return guardado, None, chave

    # --- detalhe arrastado da árvore (P.7c2) -------------------------------------------------------------------------
    def _cinzas(self) -> bool:
        """Como no PDF (`saida_folha.exportar_pdf`): plantas e cortes com os cinzas e as cores da planta."""
        from estructo.desenho.emitir import CONTEUDOS_DE_PLANTA
        folha = self.folha
        return folha is not None and folha.conteudo in CONTEUDOS_DE_PLANTA + ("Cortes",)

    def aceita_detalhe(self, documento_id: str) -> bool:
        return (bool(documento_id) and self.folha is not None and documento_id in self._documentos()
                and all(v.documento_id != documento_id for v in self.edificio.vistas_folha))   # sem repetir (26/11)

    def inserir_detalhe(self, documento_id: str, centro: QPointF) -> bool:
        """A vista nova do documento, na escala dele, centrada no ponto solto (mm de papel)."""
        from estructo.desenho import documento as dd
        doc = self._documentos().get(documento_id)
        if doc is None or self.folha is None:
            return False
        c = dd.caixa(fl.na_folha(doc, self.criterios)) or (0.0, 0.0, 0.0, 0.0)
        largura, altura = (c[2] - c[0]) * 1000.0 / doc.escala, (c[3] - c[1]) * 1000.0 / doc.escala
        posicao = (round(centro.x() - largura / 2, 1), round(centro.y() - altura / 2, 1))
        ok = bool(self.executar(fl.inserir_vista(self.edificio, self.folha_id, documento_id, posicao=posicao)))
        if ok:
            nova = self.vistas()[-1] if self.vistas() else None
            self.redesenhar()
            if nova is not None:
                self.selecionar_vista(nova.id)
        return ok

    # --- seleção e arrasto --------------------------------------------------------------------------------------------
    def vista_em(self, ponto: QPointF) -> str:
        """A vista sob o ponto (mm); a última desenhada ganha."""
        docs = self._documentos()
        for v in reversed(self.vistas()):
            doc = docs.get(v.documento_id)
            c = fl.caixa_no_papel(v, doc) if doc is not None else None
            if c is not None and c[0] <= ponto.x() <= c[2] and c[1] <= ponto.y() <= c[3]:
                return v.id
        return ""

    def selecionar_vista(self, vista_id: str) -> None:
        """Uma vista só (ou nenhuma, com ""). 04/12/2026: só o quadro e o nome mudam de cor; a folha não é refeita
        (antes cada clique redesenhava tudo, ~0,5 s numa folha de fôrmas)."""
        self.selecionar_vistas([vista_id] if vista_id else [])

    def selecionar_vistas(self, ids, principal: str | None = None) -> None:
        """A seleção toda (caixa de seleção, Shift); `principal` (ou a última) é a das propriedades e da escala."""
        ids = list(dict.fromkeys(ids))
        if any(i not in self.itens_vista for i in ids):      # o modelo mudou por fora (desfazer): refaz a folha
            existentes = {v.id for v in self.vistas()}
            if any(i in existentes for i in ids if i not in self.itens_vista):
                self.redesenhar()
            ids = [i for i in ids if i in self.itens_vista]
        nova = principal if principal in ids else (ids[-1] if ids else "")
        if ids == self.selecionadas and nova == self.selecionada:
            return
        antes = set(self.selecionadas) | ({self.selecionada} if self.selecionada else set())
        self.selecionadas, self.selecionada = ids, nova
        for vid in antes | set(ids):
            self._estilo_da_vista(vid)
        self.selecaoMudou.emit(nova)

    def arrastando(self) -> bool:
        return self._pressao is not None

    def pressionar(self, ponto: QPointF, pixel, somar: bool = False) -> None:
        vista = self.vista_em(ponto)
        if not vista:                      # 04/12/2026: no vazio começa a caixa de seleção
            self._pressao = None
            self._comecar_caixa(ponto, somar)
            return
        if somar:                          # Shift: soma ou tira a vista da seleção
            ids = [x for x in self.selecionadas if x != vista] if vista in self.selecionadas \
                else self.selecionadas + [vista]
            self.selecionar_vistas(ids)
            self._pressao = None
            return
        if vista not in self.selecionadas:
            self.selecionar_vista(vista)
        else:
            self.selecionar_vistas(self.selecionadas, principal=vista)
        self._pressao = (vista, ponto, QPointF(pixel))
        self._caixas_do_arrasto = None
        self._deslocamento = (0.0, 0.0)

    # --- caixa de seleção (pedido de 04/12/2026), como no CAD -------------------------------------------------------
    # da esquerda para a direita (janela, contorno contínuo): só o que fica inteiro dentro; da direita para a esquerda
    # (cruzamento, contorno tracejado): o que a caixa toca
    def na_caixa(self) -> bool:
        return self._caixa is not None

    def _comecar_caixa(self, ponto: QPointF, somar: bool) -> None:
        item = QGraphicsRectItem(QRectF(ponto, ponto))
        item.setZValue(30)
        self.cena.addItem(item)
        self._caixa = (QPointF(ponto), item, somar)
        self._estilo_caixa(ponto)

    def _estilo_caixa(self, ponto: QPointF) -> None:
        inicio, item, _ = self._caixa
        cruzando = ponto.x() < inicio.x()
        cor = QColor(COR_SELECAO)
        caneta = QPen(cor, 0)
        if cruzando:
            caneta.setStyle(Qt.PenStyle.DashLine)
        item.setPen(caneta)
        cor.setAlpha(28)
        item.setBrush(QBrush(cor))

    def esticar_caixa(self, ponto: QPointF) -> None:
        inicio, item, _ = self._caixa
        item.setRect(QRectF(inicio, ponto).normalized())
        self._estilo_caixa(ponto)

    def cancelar_caixa(self) -> None:
        if self._caixa is not None:
            item = self._caixa[1]
            if item.scene() is self.cena:
                self.cena.removeItem(item)
            self._caixa = None

    def vistas_na_caixa(self, inicio: QPointF, fim: QPointF) -> list[str]:
        x0, x1 = sorted((inicio.x(), fim.x()))
        y0, y1 = sorted((inicio.y(), fim.y()))
        cruzando = fim.x() < inicio.x()
        docs = self._documentos()
        achadas = []
        for v in self.vistas():
            doc = docs.get(v.documento_id)
            c = fl.caixa_no_papel(v, doc) if doc is not None else None
            if c is None:
                continue
            dentro = x0 <= c[0] and c[2] <= x1 and y0 <= c[1] and c[3] <= y1
            toca = c[0] <= x1 and x0 <= c[2] and c[1] <= y1 and y0 <= c[3]
            if dentro or (cruzando and toca):
                achadas.append(v.id)
        return achadas

    def _soltar_caixa(self, ponto: QPointF) -> None:
        inicio, _item, somar = self._caixa
        self.cancelar_caixa()
        pequena = (ponto - inicio).manhattanLength() * max(self.escala(), 1e-9) < ARRASTO_MINIMO_PX
        achadas = [] if pequena else self.vistas_na_caixa(inicio, ponto)
        if somar:
            self.selecionar_vistas(self.selecionadas + [a for a in achadas if a not in self.selecionadas])
        else:
            self.selecionar_vistas(achadas)       # clique no vazio (caixa mínima) limpa a seleção

    # pedido de 25/11/2026: o nome `arrastar(dx, dy)` é o Pan da `VistaDesenho2D` (botão do meio); o arrasto da vista
    # com o botão esquerdo tem nome próprio para não esconder o Pan
    def arrastar_vista(self, ponto: QPointF, pixel) -> None:
        vista, inicio, px = self._pressao
        if (QPointF(pixel) - px).manhattanLength() < ARRASTO_MINIMO_PX and self._deslocamento == (0.0, 0.0):
            return
        dx, dy = self._alinhado(vista, ponto.x() - inicio.x(), ponto.y() - inicio.y())
        for vid in self.selecionadas or [vista]:
            item = self.itens_vista.get(vid)
            if item is not None:
                item.setPos(dx, dy)             # prévia: só os quadros andam até soltar
        self._deslocamento = (dx, dy)

    # --- alinhamento ao mover (pedido de 25/11/2026) ------------------------------------------------------------------
    def _alinhado(self, vista_id: str, dx: float, dy: float) -> tuple[float, float]:
        """O deslocamento ajustado ao alinhamento dos outros desenhos (bordas e centros), com as linhas auxiliares
        na tela enquanto alinhado."""
        self._limpar_guias()
        if self._caixas_do_arrasto is None:       # uma vez por arrasto; o redesenho da folha a solta
            docs = self._documentos()
            self._caixas_do_arrasto = {v.id: fl.caixa_no_papel(v, docs[v.documento_id]) for v in self.vistas()
                                       if v.documento_id in docs}
        caixas = self._caixas_do_arrasto
        r = caixas.get(vista_id)
        if r is None:
            return dx, dy
        juntas = {vista_id, *(self.selecionadas if self._pressao is not None else ())}   # as que andam com ela não servem
        outros = [c for i, c in caixas.items() if c is not None and i not in juntas]
        a = fl.alinhar((r[0] + dx, r[1] + dy, r[2] + dx, r[3] + dy), outros,
                       TOLERANCIA_ALINHAR_PX / max(self.escala(), 1e-9))
        caneta = QPen(QColor(COR_GUIA), 0)
        caneta.setStyle(Qt.PenStyle.DashLine)
        for x0, y0, x1, y1 in a.guias:
            g = self.cena.addLine(x0, y0, x1, y1, caneta)
            g.setZValue(20)
            self._guias.append(g)
        return dx + a.dx, dy + a.dy

    def _limpar_guias(self) -> None:
        for g in getattr(self, "_guias", []):
            if g.scene() is self.cena:
                self.cena.removeItem(g)
        self._guias = []

    def guias(self) -> list:
        """As linhas auxiliares à mostra (x0, y0, x1, y1)."""
        return [(g.line().x1(), g.line().y1(), g.line().x2(), g.line().y2()) for g in getattr(self, "_guias", [])]

    def soltar(self, ponto: QPointF) -> None:
        self._limpar_guias()
        if self._caixa is not None:
            self._soltar_caixa(ponto)
            return
        pressao, self._pressao = self._pressao, None
        dx, dy = self._deslocamento
        self._deslocamento = (0.0, 0.0)
        if pressao is None or (dx, dy) == (0.0, 0.0):
            return
        if len(self.selecionadas) > 1 and pressao[0] in self.selecionadas:
            self.mover_varias(self.selecionadas, dx, dy)
        else:
            self.mover(pressao[0], dx, dy)

    def mover(self, vista_id: str, dx: float, dy: float) -> bool:
        return bool(self._executar_e_redesenhar(fl.mover_vista(self.edificio, vista_id, round(dx, 1), round(dy, 1))))

    def _executar_e_redesenhar(self, diferenca):
        """Executa e deixa a folha em dia. EM.10 (13/12/2026): a janela principal já redesenha a folha à frente ao
        aplicar a diferença; um segundo desenho só quando ninguém desenhou (comando recusado, `executar` de teste)."""
        antes = getattr(self, "redesenhos", 0)
        ok = self.executar(diferenca)
        if getattr(self, "redesenhos", 0) == antes:
            self.redesenhar()
        return ok

    def _juntar(self, descricao: str, fazer) -> bool:
        """Várias vistas numa ação só do desfazer: cada diferença é aplicada para a seguinte ver o estado certo,
        tudo volta, e a soma vai ao `executar` (o Ctrl+Z desfaz as vistas juntas)."""
        from estructo.modelo import comandos as cm
        difs = []
        try:
            for d in fazer():
                cm.aplicar(self.edificio, d)
                difs.append(d)
        finally:
            for d in reversed(difs):
                cm.reverter(self.edificio, d)
        if not difs:
            return False
        soma = cm.Diferenca(descricao, self.edificio.id,
                            criados=tuple(e for d in difs for e in d.criados),
                            alterados=tuple(e for d in difs for e in d.alterados),
                            apagados=tuple(e for d in difs for e in d.apagados))
        return bool(self._executar_e_redesenhar(soma))

    def mover_varias(self, ids, dx: float, dy: float) -> bool:
        return self._juntar(f"Mover {len(ids)} desenhos", lambda: (
            fl.mover_vista(self.edificio, vid, round(dx, 1), round(dy, 1)) for vid in list(ids)))

    def duplo_clique(self, ponto: QPointF) -> None:
        vista = self.vista_em(ponto)
        v = next((x for x in self.vistas() if x.id == vista), None)
        if v is not None:
            self.abrirDocumento.emit(v.documento_id)
        elif self.no_carimbo(ponto):             # CB.1: dois cliques no carimbo editam os dados dele
            self.editar_dados_do_carimbo()

    # --- CB.1 (19/12/2026, pedido do Eng. Rodrigo): dados do carimbo editáveis ---------------------------------------
    def caixa_do_carimbo(self):
        """(xmin, ymin, xmax, ymax) mm do carimbo na folha (o quadro, as revisões e as observações); None sem folha."""
        folha = self.folha
        if folha is None:
            return None
        p = self.papel()
        x0, y0, x1, y1 = p.carimbo
        try:
            pontos = [q for e in cb.desenhar(p, self._dados_do_carimbo(folha), self.criterios) for q in e.pontos]
        finally:
            self._dados_carimbo = None
        if pontos:
            x0, y0 = min(x0, *(q[0] for q in pontos)), min(y0, *(q[1] for q in pontos))
            x1, y1 = max(x1, *(q[0] for q in pontos)), max(y1, *(q[1] for q in pontos))
        return x0, y0, x1, y1

    def no_carimbo(self, ponto: QPointF) -> bool:
        caixa = self.caixa_do_carimbo()
        return caixa is not None and caixa[0] <= ponto.x() <= caixa[2] and caixa[1] <= ponto.y() <= caixa[3]

    def pedir_dados_do_carimbo(self, automaticos: dict, editados: dict, titulo: str) -> dict | None:
        """Gancho dos testes: a janela dos dados do carimbo; devolve os campos manuais ou None (cancelado)."""
        from estructo.desenho import template_escritorio as te
        from estructo_ui.janelas.carimbo import JanelaCarimbo
        janela = JanelaCarimbo(automaticos, editados, titulo, te.disponivel(self.criterios), self.canvas,
                               campos=cb.campos_do_modelo(self.criterios))
        return janela.manuais() if janela.exec() else None

    def editar_dados_do_carimbo(self) -> bool:
        """Abre os dados do carimbo da folha; o que ficar diferente do automático é gravado como manual."""
        folha = self.folha
        if folha is None:
            return False
        automaticos = cb.dados_do_carimbo(self.projeto, self.edificio, folha, self.criterios, manuais=False)
        editados = dict(getattr(folha, "carimbo_manual", {}) or {})
        manuais = self.pedir_dados_do_carimbo(automaticos, editados, folha.titulo)
        if manuais is None or manuais == editados:
            return False
        if self.gravar_carimbo is not None:
            ok = bool(self.gravar_carimbo(folha.id, manuais))
        else:
            self.edificio.folhas = cb.editar_carimbo(self.edificio.folhas, folha.id, manuais)
            ok = True
        if ok:
            self.redesenhar()
        return ok

    # --- menu do botão direito (pedido de 25/11/2026): Excluir, Abrir no editor, Mover; sem Copiar (04/12) ---
    def menu_da_vista(self, ponto: QPointF):
        """O menu da vista sob o ponto (mm de papel), já escolhida; None fora das vistas."""
        from PySide6.QtWidgets import QMenu
        vista = self.vista_em(ponto)
        if not vista and self.no_carimbo(ponto):     # CB.1: botão direito no carimbo
            menu = QMenu(self.canvas)
            menu.setObjectName("menuCarimbo")
            menu.addAction("Editar dados do carimbo…", self.editar_dados_do_carimbo)
            return menu
        if not vista:
            return None
        self.selecionar_vista(vista)
        menu = QMenu(self.canvas)
        menu.setObjectName("menuVistaFolha")
        menu.addAction("Editar detalhe 3D" if self.e_detalhe_3d(vista) else "Abrir no editor",
                       lambda: self.abrir_no_editor(vista))
        endereco = self.verificacao_da_vista(vista)
        if endereco:                     # pedido de 28/11/2026: do elemento com erro ao relatório de verificação
            menu.addAction("Ver a verificação (com erro)", lambda: abrir_relatorio_do_elemento(self.canvas, endereco))
        menu.addSeparator()
        if self.aceita_chamada(vista):   # pedido de 04/12/2026: retângulo na região → detalhe ampliado
            menu.addAction("Criar chamada de detalhe", lambda: self.comecar_chamada(vista))
            menu.addSeparator()
        if self.e_ampliado(vista):       # 04/12/2026: «DET. A - [DESCRIÇÃO]», a descrição é do usuário
            menu.addAction("Editar descrição do detalhe…", lambda: self.editar_descricao(vista))
            menu.addSeparator()
        menu.addAction("Mover", lambda: self.comecar_movimento(vista, ponto))
        if self.trocar_escala_da_vista is not None:     # 04/12/2026: escala livre pelo botão direito
            menu.addAction("Escala…", lambda: self.pedir_escala(vista))
        if self.trocar_largura_da_vista is not None and self.e_corte(vista):
            menu.addAction("Largura do corte…", lambda: self.pedir_largura(vista))     # 07/12/2026
        menu.addSeparator()
        menu.addAction("Excluir", lambda: self.apagar_selecionada())
        return menu

    def e_detalhe_3d(self, vista_id: str) -> bool:
        """O detalhe 3D que reabre na janela 3D para editar (05/12/2026)."""
        from estructo.desenho import detalhe3d_folha as d3
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        return v is not None and self.edificio is not None and d3.e_reabrivel(self.edificio, v.documento_id)

    # --- chamada de detalhe (pedido do Eng. Rodrigo, 04/12/2026 18h58–19h04 Cuiabá) ----------------------------------
    # dois cliques nos cantos opostos da região, dentro do desenho; o detalhe ampliado entra na mesma folha, no lugar
    # livre mais perto, e fica selecionado (Esc ou botão direito cancelam; o comando volta ao Selecionar)
    def aceita_chamada(self, vista_id: str) -> bool:
        from estructo.desenho import chamada_detalhe as ch
        from estructo.desenho import perspectivas_folha as pf
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = self._documentos().get(v.documento_id) if v is not None else None
        return doc is not None and not ch.e_ampliado(doc) and not pf.e_perspectiva(doc) and not pf.e_titulo(doc)

    def em_chamada(self) -> bool:
        return self._chamada is not None

    def comecar_chamada(self, vista_id: str = "") -> bool:
        vista_id = vista_id or self.selecionada
        if not vista_id or not self.aceita_chamada(vista_id):
            self.avisar("Escolha na folha o desenho da chamada (planta de fôrmas ou detalhe de armadura).")
            return False
        self.cancelar_caixa()
        self._chamada = [vista_id, None, None]
        self.canvas.viewport().setCursor(Qt.CursorShape.CrossCursor)
        self.canvas.setFocus()
        self.mensagem.emit("Chamada de detalhe: clique no primeiro canto da região (Esc cancela).")
        return True

    def clique_chamada(self, ponto: QPointF) -> bool:
        vista_id, inicio, item = self._chamada
        if inicio is None:
            if self.vista_em(ponto) != vista_id and not self._dentro_da_vista(vista_id, ponto):
                self.mensagem.emit("Chamada de detalhe: o canto tem de ficar dentro do desenho escolhido.")
                return False
            item = QGraphicsRectItem(QRectF(ponto, ponto))
            caneta = QPen(QColor(COR_SELECAO), 0)
            caneta.setStyle(Qt.PenStyle.DashLine)
            item.setPen(caneta)
            item.setZValue(30)
            self.cena.addItem(item)
            self._chamada = [vista_id, QPointF(ponto), item]
            self.mensagem.emit("Chamada de detalhe: clique no canto oposto.")
            return False
        return self.concluir_chamada(inicio, ponto)

    def _dentro_da_vista(self, vista_id: str, ponto: QPointF) -> bool:
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = self._documentos().get(v.documento_id) if v is not None else None
        c = fl.caixa_no_papel(v, doc) if doc is not None else None
        return c is not None and c[0] <= ponto.x() <= c[2] and c[1] <= ponto.y() <= c[3]

    def esticar_chamada(self, ponto: QPointF) -> None:
        _, inicio, item = self._chamada
        if inicio is not None and item is not None:
            item.setRect(QRectF(inicio, ponto).normalized())

    def cancelar_chamada(self) -> None:
        if self._chamada is not None and self._chamada[2] is not None and self._chamada[2].scene() is self.cena:
            self.cena.removeItem(self._chamada[2])
        self._chamada = None
        self.canvas.viewport().unsetCursor()
        self.mensagem.emit("")

    def concluir_chamada(self, inicio: QPointF, fim: QPointF, escala: int | None = None) -> bool:
        """A região (dois cantos, mm de papel) vira a chamada (`chamada_detalhe.criar_chamada`); recusa → aviso."""
        from estructo.desenho import chamada_detalhe as ch
        from estructo.modelo import comandos as cm
        vista_id = self._chamada[0] if self._chamada else self.selecionada
        self.cancelar_chamada()
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = self._documentos().get(v.documento_id) if v is not None else None
        if doc is None:
            return False
        reg = ch.regiao_do_papel(v, doc, (inicio.x(), inicio.y()), (fim.x(), fim.y()))
        desc = self.pedir_descricao("")           # o título sai «DET. A - [DESCRIÇÃO]»; Cancelar desiste da chamada
        if desc is None:
            return False
        try:
            dif = ch.criar_chamada(self.edificio, vista_id, reg, escala=escala, criterios=self.criterios, desc=desc)
        except (cm.ComandoRecusado, ValueError) as erro:
            self.avisar(f"Chamada de detalhe não criada: {erro}.")
            return False
        ok = bool(self._executar_e_redesenhar(dif))
        if ok:
            nova = next((e.id for e in dif.criados if e.tipo == "VistaFolha"), "")
            self.selecionar_vista(nova)
            if dif.descricao.endswith(ch.FORA_DA_FOLHA):
                self.avisar("O detalhe ampliado não coube na folha e ficou fora dela, à direita, em vermelho. Mova-o "
                            "para um lugar livre, troque a escala ou leve-o para outra folha antes de emitir.")
        return ok

    def e_ampliado(self, vista_id: str) -> bool:
        from estructo.desenho import chamada_detalhe as ch
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = self._documentos().get(v.documento_id) if v is not None else None
        return doc is not None and ch.e_ampliado(doc)

    def pedir_descricao(self, atual: str) -> str | None:
        """Gancho dos testes: a [DESCRIÇÃO] do título «DET. A - [DESCRIÇÃO]»; None = cancelado."""
        from PySide6.QtWidgets import QInputDialog
        texto, ok = QInputDialog.getText(self, "Chamada de detalhe",
                                         "Descrição do detalhe (título «DET. A - DESCRIÇÃO»; pode ficar vazia):",
                                         text=atual)
        return texto.strip() if ok else None

    def editar_descricao(self, vista_id: str) -> bool:
        """Troca a descrição do ampliado: o título é refeito, as anotações do usuário ficam."""
        from estructo.desenho import chamada_detalhe as ch
        from estructo.modelo import comandos as cm
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = self._documentos().get(v.documento_id) if v is not None else None
        if doc is None or not ch.e_ampliado(doc):
            return False
        desc = self.pedir_descricao(ch.descricao(doc))
        if desc is None or desc == ch.descricao(doc):
            return False
        try:
            dif = ch.alterar_chamada(self.edificio, vista_id, desc=desc)
        except (cm.ComandoRecusado, ValueError) as erro:
            self.avisar(f"Descrição não alterada: {erro}.")
            return False
        return bool(self._executar_e_redesenhar(dif))

    def avisar(self, texto: str) -> None:
        """Gancho dos testes: o aviso de recusa."""
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information(self, "Chamada de detalhe", texto)
    def perguntar_escala(self, atual: int) -> int | None:
        """Gancho dos testes: o N da escala 1:N, livre (pedido de 04/12/2026 18h56 Cuiabá)."""
        from PySide6.QtWidgets import QInputDialog
        n, ok = QInputDialog.getInt(self.canvas, "Escala do desenho", "Escala 1:", int(atual), 1, 5000, 5)
        return int(n) if ok else None

    def e_corte(self, vista_id: str) -> bool:
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = next((d for d in self.edificio.documentos if v is not None and d.id == v.documento_id), None)
        return doc is not None and plf.e_corte(doc)

    def perguntar_largura(self, atual: int) -> int | None:
        """Gancho dos testes: a largura do corte esquemático em % (50 a 100) da largura do desenho."""
        from PySide6.QtWidgets import QInputDialog
        from estructo_ui.corte_esquematico import FATOR_LARGURA_MINIMO
        n, ok = QInputDialog.getInt(self.canvas, "Largura do corte esquemático",
                                    "Largura do prédio (%; os textos e as alturas não mudam):", int(atual),
                                    round(FATOR_LARGURA_MINIMO * 100), 100, 5)
        return int(n) if ok else None

    def pedir_largura(self, vista_id: str) -> bool:
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = next((d for d in self.edificio.documentos if v is not None and d.id == v.documento_id), None)
        if doc is None or self.trocar_largura_da_vista is None:
            return False
        atual = round(plf.fator_largura(doc) * 100)
        n = self.perguntar_largura(atual)
        if n is None or n == atual:
            return False
        self.selecionar_vista(vista_id)
        return bool(self.trocar_largura_da_vista(vista_id, n / 100.0))

    def pedir_escala(self, vista_id: str) -> bool:
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        if v is None or self.trocar_escala_da_vista is None:
            return False
        n = self.perguntar_escala(v.escala)
        if n is None or n == v.escala:
            return False
        self.selecionar_vista(vista_id)
        return bool(self.trocar_escala_da_vista(str(n)))

    def verificacao_da_vista(self, vista_id: str) -> str:
        """`elemento/<id>` do detalhe da vista quando ele tem erro de verificação; "" sem erro."""
        from estructo.desenho.propriedades_folha import propriedades_da_folha
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        doc = next((d for d in self.edificio.documentos if v is not None and d.id == v.documento_id), None)
        if doc is None or self.folha is None:
            return ""
        eid = propriedades_da_folha(self.projeto, self.edificio, self.folha, self.criterios).com_erro_ids.get(doc.nome)
        return f"elemento/{eid}" if eid else ""

    def abrir_no_editor(self, vista_id: str) -> None:
        v = next((x for x in self.vistas() if x.id == vista_id), None)
        if v is not None:
            self.abrirDocumento.emit(v.documento_id)

    def movendo(self) -> bool:
        return self._movimento is not None

    def comecar_movimento(self, vista_id: str, base: QPointF) -> None:
        """Mover como no CAD: a vista segue o cursor a partir do ponto base; o clique esquerdo coloca, Esc
        cancela."""
        self._movimento = (vista_id, QPointF(base), False)
        self._caixas_do_arrasto = None
        self.canvas.viewport().setCursor(Qt.CursorShape.SizeAllCursor)
        self.canvas.setFocus()

    def seguir(self, ponto: QPointF) -> None:
        vista, base, _ = self._movimento
        dx, dy = self._alinhado(vista, ponto.x() - base.x(), ponto.y() - base.y())
        item = self.itens_vista.get(vista)
        if item is not None:
            item.setPos(dx, dy)

    def cancelar_movimento(self) -> None:
        self._movimento = None
        self.canvas.viewport().unsetCursor()
        self.redesenhar()

    def colocar(self, ponto: QPointF) -> bool:
        vista, base, _ = self._movimento
        dx, dy = self._alinhado(vista, ponto.x() - base.x(), ponto.y() - base.y())
        self._limpar_guias()
        self._movimento = None
        self.canvas.viewport().unsetCursor()
        dx, dy = round(dx, 1), round(dy, 1)
        # sem «Copiar» (04/12/2026 18h56 Cuiabá): o mesmo desenho duas vezes nas folhas duplicaria o detalhe
        return self.mover(vista, dx, dy)

    def confirmar_exclusao(self, texto: str) -> bool:
        """Gancho dos testes: a pergunta de confirmação da exclusão (pedido de 25/11/2026)."""
        from PySide6.QtWidgets import QMessageBox
        caixa = QMessageBox(QMessageBox.Icon.Warning, "Excluir da folha", texto,
                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        caixa.setObjectName("caixaExcluirDaFolha")
        caixa.button(QMessageBox.StandardButton.Yes).setText("Excluir e deixar fora da emissão")
        caixa.button(QMessageBox.StandardButton.No).setText("Cancelar")
        caixa.setDefaultButton(QMessageBox.StandardButton.No)
        return caixa.exec() == QMessageBox.StandardButton.Yes

    def apagar_selecionada(self) -> bool:
        """Delete ou «Excluir»: pede confirmação (pedido de 25/11/2026), porque o detalhe sai da emissão; o de
        armadura que fica sem folha ganha a tarja «Desenho fora do projeto»."""
        if len(self.selecionadas) > 1:
            return self._apagar_varias()
        if not self.selecionada:
            return False
        v = next((x for x in self.vistas() if x.id == self.selecionada), None)
        doc = self._documentos().get(v.documento_id) if v is not None else None
        nome = (v.nome if v is not None else "") or "o desenho"
        outras = [x for x in self.edificio.vistas_folha
                  if v is not None and x.documento_id == v.documento_id and x.id != v.id]
        if doc is not None and doc.tipo != "detalhe_tipico" and not outras:
            texto = (f"«{nome}» vai sair desta folha e ficar FORA DA EMISSÃO: não está em nenhuma outra folha.\n\n"
                     "O desenho continua no projeto com a tarja «Desenho fora do projeto» até voltar para uma folha.\n\n"
                     "Confirma que é intencional?")
        else:
            texto = f"Tirar «{nome}» desta folha?"
        if not self.confirmar_exclusao(texto):
            return False
        ok = self.executar(fl.apagar_vista(self.edificio, self.selecionada))
        if ok:
            self.selecionada = ""
            self.selecionadas = []
        self.redesenhar()
        if ok:
            self.selecaoMudou.emit("")                    # a escala do desenho apagado não fica na barra
        return bool(ok)

    def _apagar_varias(self) -> bool:
        ids = list(self.selecionadas)
        vistas = {v.id: v for v in self.vistas()}
        docs = self._documentos()
        fora = [vistas[i].nome or "desenho" for i in ids if i in vistas
                and docs.get(vistas[i].documento_id) is not None
                and docs[vistas[i].documento_id].tipo != "detalhe_tipico"
                and not [x for x in self.edificio.vistas_folha
                         if x.documento_id == vistas[i].documento_id and x.id not in ids]]
        texto = f"Tirar {len(ids)} desenhos desta folha?"
        if fora:
            texto += ("\n\nFicam FORA DA EMISSÃO (não estão em nenhuma outra folha), com a tarja «Desenho fora do "
                      "projeto»: " + ", ".join(f"«{n}»" for n in fora) + ".\n\nConfirma que é intencional?")
        if not self.confirmar_exclusao(texto):
            return False
        ok = self._juntar(f"Tirar {len(ids)} desenhos da folha",
                          lambda: (fl.apagar_vista(self.edificio, vid) for vid in ids))
        if ok:
            self.selecionada, self.selecionadas = "", []
            self.redesenhar()
            self.selecaoMudou.emit("")
        return ok


class AbaFolha(QWidget):
    """Aba do editor de folhas: barra (inserir documento, escala da vista, Enquadrar, avisos) e a folha."""

    def __init__(self, projeto, edificio, folha_id: str, executar, parent=None, atualizar=None,
                 salvar=None, criar_folhas=None, sair_e_salvar=None, escolher_detalhe=None,
                 alterar_criterios=None, caminho_espacamentos=None, editar_carimbo=None) -> None:
        super().__init__(parent)
        self.setObjectName("abaFolha")
        self.folha_id = folha_id
        # pedido de 25/11/2026: «Sair e salvar» grava o projeto e fecha a aba; `sair_e_salvar(aba) -> bool` é da
        # janela principal (sem ela, o botão fica escondido)
        self._sair_e_salvar = sair_e_salvar
        # pedido de 25/11/2026: `escolher_detalhe() -> DetalheTipico | None` abre a biblioteca do escritório
        self._escolher_detalhe = escolher_detalhe
        # 27/11/2026: `refazer_planta(doc, escala) -> dxf` refaz a planta de fôrmas na escala nova (a janela
        # principal, pela vista da planta); sem ele, trocar a escala só amplia o desenho guardado
        self.refazer_planta = None
        # 04/12/2026: `refazer_corte(doc, escala) -> dxf` refaz o corte esquemático na escala nova com os textos na
        # mesma altura impressa (pedido do Eng. Rodrigo, 18h56 Cuiabá)
        self.refazer_corte = None
        # MET.28b: `refazer_metalica(doc, escala) -> Diferenca | None` refaz o desenho da estrutura metálica na escala nova
        self.refazer_metalica = None
        # pedido de 25/11/2026: os espaçamentos da folha à mão; `alterar_criterios(criterios) -> bool` grava os
        # critérios de pranchas (a janela principal, com desfazer); `caminho_espacamentos` é o arquivo das predefinições
        self._alterar_criterios = alterar_criterios
        self._caminho_espacamentos = caminho_espacamentos
        # «Puxar detalhes» com as folhas de continuação: `criar_folhas(folhas) -> bool` põe as folhas novas na lista
        # de emissão (a janela principal, no desfazer das configurações); sem ela, entram direto no edifício
        self._criar_folhas = criar_folhas
        # P.7k: `salvar(folha_id) -> bool` grava «aguardando emissão» (a janela principal, no desfazer das configurações)
        self._gravar_salvar = salvar
        # P.7g: `atualizar(folha_id, data) -> bool` grava a revisão (a janela principal, no desfazer das configurações)
        self._gravar_atualizacao = atualizar
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        # P.7g (DOC-20) e pedido de 14/11/2026: as propriedades da folha vão para o painel Propriedades (a janela
        # principal mostra `propriedades` com nada selecionado), com a marcação vermelha de atualizar embaixo
        self.propriedades = PainelPropriedadesFolha(self)
        self.sinal = self.propriedades.sinal
        self.sinal_texto = self.propriedades.sinal_texto
        self.botao_atualizar = self.propriedades.botao_atualizar
        # 26/11/2026 22h15 Cuiabá (Eng. Rodrigo, «texto escondido»): em janela estreita os botões encolhiam e cortavam
        # o texto; agora a barra tem dois blocos, numa linha quando cabe e em duas quando não cabe (`BarraDobravel`)
        barra = BarraDobravel()
        barra.setObjectName("barraFolha")
        linha = barra.linha_edicao
        linha.addWidget(QLabel("Documento"))
        self.documentos = QComboBox()
        self.documentos.setObjectName("documentosFolha")
        self.documentos.setMinimumWidth(220)
        linha.addWidget(self.documentos)
        self.inserir = QPushButton("Inserir na folha")
        self.inserir.setObjectName("inserirVista")
        linha.addWidget(self.inserir)
        self.montar = QPushButton("Montar automaticamente")
        self.montar.setObjectName("montarFolha")
        self.montar.setToolTip("Distribui nesta folha os documentos que ainda não estão em nenhuma folha, pela "
                               "ordenação e pelos espaçamentos dos critérios de pranchas")
        linha.addWidget(self.montar)
        self.puxar = QPushButton("Puxar detalhes…")
        self.puxar.setObjectName("puxarDetalhes")
        self.puxar.setToolTip("Escolhe os detalhes por pavimento e categoria (por exemplo, as vigas de um pavimento) e "
                              "os coloca nesta folha, separados por pavimento (DOC-18)")
        linha.addWidget(self.puxar)
        self.redistribuir = QPushButton("Redistribuir")
        self.redistribuir.setObjectName("redistribuirFolha")
        self.redistribuir.setToolTip("Reorganiza os desenhos que estão na folha pela regra da montagem automática "
                                     "(por exemplo, depois de excluir um detalhe)")
        linha.addWidget(self.redistribuir)
        self.botao_tipico = QPushButton("Adicionar detalhe típico")
        self.botao_tipico.setObjectName("adicionarDetalheTipico")
        self.botao_tipico.setToolTip("Escolhe um detalhe da biblioteca de detalhes típicos e o põe na folha, na área "
                                     "reservada aos detalhes típicos (pé da folha) quando couber")
        self.botao_tipico.setVisible(escolher_detalhe is not None)
        linha.addWidget(self.botao_tipico)
        # pedido do Eng. Rodrigo (04/12/2026): retângulo numa região do desenho escolhido → detalhe ampliado vivo
        self.botao_chamada = QPushButton("Chamada de detalhe")
        self.botao_chamada.setObjectName("chamadaDetalhe")
        self.botao_chamada.setToolTip("Marca uma região do desenho escolhido com um retângulo (dois cliques) e cria o "
                                      "detalhe ampliado dela nesta folha, ligado ao original, na escala dos critérios "
                                      "(1:50 → 1:25); no editor do detalhe entram cotas, notas e hachuras")
        linha.addWidget(self.botao_chamada)
        linha = barra.linha_saida
        linha.addWidget(QLabel("Escala da vista 1:"))
        self.escala = QComboBox()
        self.escala.setObjectName("escalaVista")
        self.escala.setEditable(True)
        self.escala.addItems(["10", "20", "25", "50", "75", "100", "200"])
        self.escala.setEnabled(False)
        linha.addWidget(self.escala)
        enquadrar = QPushButton("Enquadrar")
        linha.addWidget(enquadrar)
        # pedido de 25/11/2026 (23h40): os espaçamentos num menu próprio, fora da barra
        from PySide6.QtWidgets import QMenu, QWidgetAction
        self.botao_espacamentos = QPushButton("Espaçamentos")
        self.botao_espacamentos.setObjectName("botaoEspacamentos")
        self.botao_espacamentos.setToolTip("Espaçamento entre os desenhos e até a borda, com predefinições salvas")
        self.menu_espacamentos = QMenu(self.botao_espacamentos)
        self.menu_espacamentos.setObjectName("menuEspacamentos")
        acao = QWidgetAction(self.menu_espacamentos)
        acao.setDefaultWidget(self._barra_espacamentos())
        self.menu_espacamentos.addAction(acao)
        self.menu_espacamentos.aboutToShow.connect(self._mostrar_espacamentos)
        self.botao_espacamentos.setMenu(self.menu_espacamentos)
        linha.addWidget(self.botao_espacamentos)
        linha.addStretch(1)
        self.exportar_dxf = QPushButton("Exportar DXF")
        self.exportar_dxf.setObjectName("exportarFolhaDxf")
        self.exportar_pdf = QPushButton("Exportar PDF")
        self.exportar_pdf.setObjectName("exportarFolhaPdf")
        # 26/11/2026 22h56 Cuiabá: «Salvar folha» e «Sair e salvar» pareciam repetidos; ficou só o «Sair», que pergunta
        # se salva (grava o projeto e deixa a folha aguardando emissão) ou descarta as alterações. O botão continua
        # existindo (escondido) para quem chama `salvar_folha` sem a janela principal
        self.botao_salvar = QPushButton("Salvar folha")
        self.botao_salvar.setObjectName("salvarFolha")
        self.botao_salvar.setToolTip("A folha montada fica «aguardando emissão» (DOC-18)")
        self.botao_salvar.setVisible(sair_e_salvar is None)
        linha.addWidget(self.botao_salvar)
        linha.addWidget(self.exportar_dxf)
        linha.addWidget(self.exportar_pdf)
        linha.addSpacing(16)
        self.botao_sair = QPushButton("Sair")
        self.botao_sair.setObjectName("sairSalvarFolha")
        self.botao_sair.setToolTip("Fecha a folha; com alterações, pergunta se salva (grava o projeto e deixa a folha "
                                   "aguardando emissão) ou descarta")
        self.botao_sair.setVisible(sair_e_salvar is not None)
        linha.addWidget(self.botao_sair)
        barra.travar_larguras()
        coluna.addWidget(barra)
        # SF.1 (Eng. Rodrigo, 19/12/2026): a faixa âmbar da folha desatualizada (o modelo ou um detalhe mudou depois
        # que ela foi montada), com o que mudou e «Atualizar folha»; `atualizar_folha(folha_id) -> bool` é da janela
        # principal (refaz plantas, cortes e notas, otimiza os textos das lajes e tira a marca)
        self.atualizar_folha = None
        self.faixa_desatualizada = QFrame()
        self.faixa_desatualizada.setObjectName("faixaFolhaDesatualizada")
        self.faixa_desatualizada.setProperty("aviso", "ambar")
        faixa = QHBoxLayout(self.faixa_desatualizada)
        faixa.setContentsMargins(10, 4, 6, 4)
        self.texto_desatualizada = QLabel()
        self.texto_desatualizada.setObjectName("textoFolhaDesatualizada")
        self.texto_desatualizada.setWordWrap(True)
        faixa.addWidget(self.texto_desatualizada, 1)
        self.botao_atualizar_folha = QPushButton("Atualizar folha")
        self.botao_atualizar_folha.setObjectName("atualizarFolha")
        self.botao_atualizar_folha.setToolTip("Refaz a planta, o corte e as notas pelo modelo de agora e o acabamento "
                                              "dos detalhes (textos das lajes), mantendo a disposição da folha")
        self.botao_atualizar_folha.clicked.connect(self._atualizar_folha)
        faixa.addWidget(self.botao_atualizar_folha)
        self.faixa_desatualizada.setVisible(False)
        coluna.addWidget(self.faixa_desatualizada)
        self.vista = VistaFolha(projeto, edificio, folha_id, executar, self)
        self.vista.trocar_escala_da_vista = self.trocar_escala
        # CB.1: `editar_carimbo(folha_id, manuais) -> bool` grava os dados do carimbo editados (lista de emissão)
        self.vista.gravar_carimbo = editar_carimbo
        self.vista.trocar_largura_da_vista = self.trocar_largura_corte
        coluna.addWidget(self.vista, 1)
        self.dica = QLabel()                   # a dica do comando em curso (chamada de detalhe)
        self.dica.setObjectName("dicaComandoFolha")
        self.dica.setStyleSheet("padding:3px 8px; font-weight:600;")
        self.dica.setVisible(False)
        coluna.addWidget(self.dica)
        self.vista.mensagem.connect(lambda t: (self.dica.setText(t), self.dica.setVisible(bool(t))))
        self.avisos = QLabel()
        self.avisos.setObjectName("avisosFolha")
        self.avisos.setWordWrap(True)
        self.avisos.setStyleSheet("color:#9A6700; padding:3px 8px;")
        coluna.addWidget(self.avisos)
        self.inserir.clicked.connect(self.inserir_documento)
        self.montar.clicked.connect(self.montar_automaticamente)
        self.puxar.clicked.connect(self._pedir_detalhes)
        self.redistribuir.clicked.connect(lambda: self.redistribuir_folha())
        self.botao_tipico.clicked.connect(lambda: self.adicionar_detalhe_tipico())
        self.botao_chamada.clicked.connect(lambda: self.vista.comecar_chamada())
        self.botao_salvar.clicked.connect(lambda: self.salvar_folha())
        self.botao_sair.clicked.connect(lambda: self.sair_e_salvar())
        enquadrar.clicked.connect(self.vista.enquadrar)
        self.exportar_dxf.clicked.connect(lambda: self._pedir_arquivo("dxf"))
        self.exportar_pdf.clicked.connect(lambda: self._pedir_arquivo("pdf"))
        self.escala.activated.connect(lambda *_: self.trocar_escala(self.escala.currentText()))
        self.escala.lineEdit().editingFinished.connect(lambda: self.trocar_escala(self.escala.currentText()))
        self.vista.selecaoMudou.connect(self._ao_selecionar)
        self.vista.folhaMudou.connect(self._atualizar)
        self.botao_atualizar.clicked.connect(lambda: self.atualizar_detalhamento())
        self._atualizar()
        self._mostrar_espacamentos()

    # --- espaçamentos à mão (pedido de 25/11/2026) --------------------------------------------------------------------
    def _barra_espacamentos(self) -> QWidget:
        """O painel do menu «Espaçamentos»: os três números (mm), as predefinições e «Aplicar»."""
        from PySide6.QtWidgets import QDoubleSpinBox, QFormLayout

        from estructo.modelo.pranchas import FAIXAS
        painel = QWidget()
        painel.setObjectName("painelEspacamentos")
        forma = QFormLayout(painel)
        forma.setContentsMargins(10, 8, 10, 8)
        self.campos_espacamento = {}
        for chave, rotulo, campo in (("horizontal", "Entre desenhos, lado a lado (mm)", "espacamento_horizontal"),
                                     ("vertical", "Entre desenhos, um sobre o outro (mm)", "espacamento_vertical"),
                                     ("borda", "Dos desenhos até a borda (mm)", "afastamento_moldura")):
            caixa = QDoubleSpinBox()
            caixa.setObjectName(f"espacamento_{chave}")
            caixa.setDecimals(1)
            caixa.setSingleStep(5.0)
            caixa.setRange(*FAIXAS[campo])
            forma.addRow(rotulo, caixa)
            self.campos_espacamento[chave] = caixa
        self.predefinicoes = QComboBox()
        self.predefinicoes.setObjectName("predefinicaoEspacamentos")
        self.predefinicoes.setMinimumWidth(180)
        self.predefinicoes.activated.connect(lambda i: self.usar_predefinicao(self.predefinicoes.itemText(i)))
        forma.addRow("Predefinição", self.predefinicoes)
        botoes = QHBoxLayout()
        self.salvar_predefinicao = QPushButton("Salvar como…")
        self.salvar_predefinicao.setObjectName("salvarPredefinicaoEspacamentos")
        self.salvar_predefinicao.setToolTip("Guarda estes espaçamentos com um nome, para usar em outras folhas e "
                                            "outros projetos (pasta das bibliotecas)")
        self.salvar_predefinicao.clicked.connect(lambda: self.salvar_espacamentos())
        self.botao_aplicar_espacamentos = QPushButton("Aplicar")
        self.botao_aplicar_espacamentos.setObjectName("aplicarEspacamentos")
        self.botao_aplicar_espacamentos.setDefault(True)
        self.botao_aplicar_espacamentos.clicked.connect(lambda: self.aplicar_espacamentos())
        botoes.addWidget(self.salvar_predefinicao)
        botoes.addStretch(1)
        botoes.addWidget(self.botao_aplicar_espacamentos)
        forma.addRow(botoes)
        return painel

    def _criterios_atuais(self):
        from estructo.modelo.pranchas import CriteriosPranchas
        return self.vista.criterios or CriteriosPranchas()

    def _listar_predefinicoes(self) -> list:
        from estructo.desenho import espacamentos_folha as ef
        return ef.abrir(self._caminho_espacamentos) if self._caminho_espacamentos else []

    def _mostrar_espacamentos(self) -> None:
        from estructo.desenho import espacamentos_folha as ef
        atual = ef.dos_criterios(self._criterios_atuais())
        for k, caixa in self.campos_espacamento.items():
            caixa.blockSignals(True)
            caixa.setValue(getattr(atual, k))
            caixa.blockSignals(False)
        self.predefinicoes.blockSignals(True)
        self.predefinicoes.clear()
        lista = self._listar_predefinicoes()
        igual = next((e.nome for e in lista if ef.iguais(e, atual)), "")
        self.predefinicoes.addItem("(personalizado)" if not igual else igual)
        for e in lista:
            if e.nome != igual:
                self.predefinicoes.addItem(e.nome)
        self.predefinicoes.setCurrentIndex(0)
        self.predefinicoes.setEnabled(bool(lista))
        self.salvar_predefinicao.setEnabled(self._caminho_espacamentos is not None)
        self.predefinicoes.blockSignals(False)

    def perguntar_reorganizar(self) -> bool:
        """Gancho dos testes: depois de mudar os espaçamentos, reorganizar a folha por eles?"""
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(self, "Espaçamentos da folha",
                                 "Os espaçamentos mudaram. Reorganizar os desenhos desta folha de acordo com eles?",
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                 QMessageBox.StandardButton.Yes)
        return r == QMessageBox.StandardButton.Yes

    def aplicar_espacamentos(self, valores=None) -> bool:
        """Grava nos critérios de pranchas do projeto os espaçamentos dos campos (ou `valores`, um Espacamentos) e
        pergunta se reorganiza a folha (Redistribuir). Devolve se os critérios mudaram."""
        from estructo.desenho import espacamentos_folha as ef
        if getattr(self, "menu_espacamentos", None) is not None:
            self.menu_espacamentos.close()
        antes = self._criterios_atuais()
        novo = valores or ef.Espacamentos("", *(self.campos_espacamento[k].value() for k in ef.CAMPOS))
        if ef.iguais(novo, ef.dos_criterios(antes)):
            return False
        try:
            criterios = ef.nos_criterios(antes, novo)
        except ValueError as erro:
            self.avisos.setText(f"Espaçamento inválido: {erro}")
            self.avisos.setVisible(True)
            self._mostrar_espacamentos()
            return False
        if self._alterar_criterios is not None:
            ok = bool(self._alterar_criterios(criterios))
        else:
            self.vista.projeto.criterios_pranchas = criterios
            ok = True
        self._mostrar_espacamentos()
        self.vista.redesenhar()
        self._atualizar()
        if ok and self.vista.vistas() and self.perguntar_reorganizar():
            self.redistribuir_folha()
        return ok

    def usar_predefinicao(self, nome: str) -> bool:
        e = next((x for x in self._listar_predefinicoes() if x.nome == nome), None)
        return self.aplicar_espacamentos(e) if e is not None else False

    def pedir_nome_predefinicao(self) -> str:
        """Gancho dos testes: o nome da predefinição nova."""
        from PySide6.QtWidgets import QInputDialog
        nome, ok = QInputDialog.getText(self, "Salvar espaçamentos", "Nome da predefinição:")
        return nome if ok else ""

    def salvar_espacamentos(self, nome: str | None = None) -> bool:
        from estructo.desenho import espacamentos_folha as ef
        if self._caminho_espacamentos is None:
            return False
        nome = self.pedir_nome_predefinicao() if nome is None else nome
        if not nome.strip():
            return False
        try:
            ef.salvar_como(self._caminho_espacamentos, ef.dos_criterios(self._criterios_atuais(), nome))
        except (OSError, ValueError) as erro:
            self.avisos.setText(f"Não foi possível salvar a predefinição: {erro}")
            self.avisos.setVisible(True)
            return False
        self._mostrar_espacamentos()
        return True

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt): o modelador pode ter mudado com a aba escondida
        super().showEvent(evento)
        if getattr(self, "redesenhar_pendente", False):     # EM.10: mudou com a aba escondida (`redesenhar_folhas`)
            self.redesenhar_pendente = False
            self.vista.redesenhar()                          # o folhaMudou já chama o `_atualizar`
            return
        self._atualizar()

    def descricao_pendente(self) -> str:
        from estructo.modelo.emissao import descricao_das_alteracoes
        folha = self.vista.folha
        return descricao_das_alteracoes(folha.alteracoes) if folha is not None else ""

    def atualizar_detalhamento(self, data: str | None = None, confirmar: bool = True) -> bool:
        """Atualizar e confirmar (DOC-21): mostra a descrição da revisão e, confirmada, grava a revisão seguinte."""
        import datetime

        from estructo.modelo.emissao import ATUALIZAR, atualizar_detalhamento
        folha = self.vista.folha
        if folha is None or folha.status != ATUALIZAR:
            return False
        descricao = self.descricao_pendente() or "Revisão"
        if confirmar:
            from PySide6.QtWidgets import QMessageBox
            resposta = QMessageBox.question(
                self, "Atualizar detalhamento",
                f"A folha {folha.titulo} passa para a revisão R{folha.revisao + 1:02d}, aguardando emissão:\n\n"
                f"{descricao}\n\nConfirmar?")
            if resposta != QMessageBox.StandardButton.Yes:
                return False
        data = data or datetime.date.today().strftime("%d/%m/%Y")
        if self._gravar_atualizacao is not None:
            ok = bool(self._gravar_atualizacao(self.folha_id, data))
        else:
            atualizar_detalhamento(folha, data)
            ok = True
        self.vista.redesenhar()
        self._atualizar()
        return ok

    def _faixa_desatualizada(self) -> None:
        """SF.1: a faixa âmbar aparece só com a folha desatualizada."""
        from estructo.modelo.emissao import descricao_desatualizada
        folha = self.vista.folha
        marca = bool(folha is not None and folha.desatualizada)
        if marca:
            self.texto_desatualizada.setText("⚠ Folha desatualizada: " + descricao_desatualizada(folha) + ".")
        self.botao_atualizar_folha.setVisible(self.atualizar_folha is not None)
        self.faixa_desatualizada.setVisible(marca)

    def _atualizar_folha(self) -> bool:
        if self.atualizar_folha is None:
            return False
        ok = bool(self.atualizar_folha(self.folha_id))
        self._faixa_desatualizada()
        return ok

    @fl.com_memoria      # E1 (11/12/2026): caixas dos documentos e relação do aço contadas uma vez
    def _atualizar(self) -> None:
        self._faixa_desatualizada()
        self.propriedades.atualizar()
        vista = self.vista
        atual = self.documentos.currentData()
        self.documentos.clear()
        com_vista = {v.documento_id for v in vista.edificio.vistas_folha}   # o que já está numa folha não repete
        for d in vista.edificio.documentos:
            if d.id not in com_vista:
                self.documentos.addItem(f"{d.nome} (1:{d.escala})", d.id)
        if atual is not None and self.documentos.findData(atual) >= 0:
            self.documentos.setCurrentIndex(self.documentos.findData(atual))
        self.inserir.setEnabled(self.documentos.count() > 0)
        avisos = vista.avisos()
        conflitos = vista.conflitos()
        if conflitos:
            avisos = ["Emissão travada até resolver os conflitos (em vermelho): " + " ".join(conflitos)] + avisos
        self.avisos.setText("  •  ".join(avisos))
        self.avisos.setVisible(bool(avisos))

    def _ao_selecionar(self, vista_id: str) -> None:
        v = next((x for x in self.vista.vistas() if x.id == vista_id), None)
        self.escala.setEnabled(v is not None)
        if v is not None:
            self.escala.setCurrentText(str(v.escala))

    def inserir_documento(self) -> bool:
        from estructo.modelo.comandos import ComandoRecusado
        doc_id = self.documentos.currentData()
        if doc_id is None:
            return False
        try:
            dif = fl.inserir_vista(self.vista.edificio, self.folha_id, doc_id, criterios=self.vista.criterios)
        except ComandoRecusado as recusa:
            self.avisos.setText(f"Não foi possível: {recusa}")
            self.avisos.setVisible(True)
            return False
        ok = self.vista.executar(dif)
        self.vista.redesenhar()
        if ok and getattr(dif, "criados", None):
            self.vista.selecionar_vista(dif.criados[0].id)       # só a nova: com a de antes junto, o arrasto levava as duas
        self._ao_selecionar(self.vista.selecionada)
        return bool(ok)

    def montar_automaticamente(self) -> bool:
        """P.7e: os documentos sem vista entram nesta folha pelos critérios; avisa os que não couberam."""
        from estructo.desenho import montagem as mt
        ed = self.vista.edificio
        r = mt.montar(ed, [self.folha_id], criterios=self.vista.criterios)
        ok = bool(not r.diferenca.vazia and self.vista.executar(r.diferenca))
        self.vista.redesenhar()
        nomes = {d.id: d.nome for d in ed.documentos}
        avisos = []
        if r.nao_couberam:
            avisos.append("Não couberam nesta folha: " + ", ".join(nomes[i] for i in r.nao_couberam) + ".")
        avisos += [f"{nomes[i]} reduzido de 1:{a} para 1:{b}." for i, (a, b) in r.reduzidos.items()]
        if not ok and not avisos:
            avisos.append("Nenhum documento novo para montar: todos já estão em alguma folha.")
        if avisos:
            self.avisos.setText("  •  ".join(avisos + self.vista.avisos()))
            self.avisos.setVisible(True)
        return ok

    def adicionar_detalhe_tipico(self, detalhes=None) -> bool:
        """Pedido de 25/11/2026: os detalhes típicos escolhidos na biblioteca (vários de uma vez) entram na folha como
        detalhes da prancha: na faixa livre do pé; senão, onde couber; senão, do lado de fora do papel (não saem na
        emissão). Um Ctrl+Z desfaz tudo."""
        from estructo.modelo.comandos import ComandoRecusado
        if detalhes is None and self._escolher_detalhe is not None:
            detalhes = self._escolher_detalhe()
        if detalhes is not None and not isinstance(detalhes, (list, tuple)):
            detalhes = [detalhes]
        if not detalhes:
            return False
        try:
            dif, fora = fl.adicionar_detalhes_tipicos(self.vista.edificio, self.folha_id, detalhes,
                                                      self.vista.criterios)
        except ComandoRecusado as recusa:
            self.avisos.setText(f"Não foi possível: {recusa}")
            self.avisos.setVisible(True)
            return False
        ok = bool(self.vista.executar(dif))
        self.vista.redesenhar()
        self._atualizar()
        novas = [e.id for e in dif.criados if e.tipo == "VistaFolha"]
        if ok and novas:
            self.vista.selecionar_vista(novas[-1])
        if ok and fora:
            nomes = {e.id: getattr(e.objeto, "nome", "") for e in dif.criados}
            self.avisos.setText("Sem lugar na folha, ficaram do lado de fora (à direita) e não saem na emissão: "
                                + ", ".join(nomes.get(i, i) for i in fora) + ".  •  " + self.avisos.text())
            self.avisos.setVisible(True)
        return ok

    def redistribuir_folha(self) -> bool:
        """Pedido de 25/11/2026: as vistas da folha reorganizadas pela regra da montagem (um Ctrl+Z desfaz)."""
        from estructo.desenho import montagem as mt
        ed = self.vista.edificio
        r = mt.redistribuir(ed, self.folha_id, criterios=self.vista.criterios)
        ok = bool(not r.diferenca.vazia and self.vista.executar(r.diferenca))
        self.vista.redesenhar()
        nomes = {v.id: v.nome for v in self.vista.vistas()}
        avisos = []
        if r.nao_couberam:
            avisos.append("Ficaram onde estavam (não cabem na redistribuição): "
                          + ", ".join(nomes.get(i, i) for i in r.nao_couberam) + ".")
        if not ok and not avisos:
            avisos.append("Nada a redistribuir: os desenhos já estão na ordem da montagem.")
        if avisos:
            self.avisos.setText("  •  ".join(avisos + self.vista.avisos()))
            self.avisos.setVisible(True)
        return ok

    def _pedir_detalhes(self) -> None:
        dialogo = DialogoPuxarDetalhes(self.vista.edificio, getattr(self.vista.folha, "pavimento_id", ""), self)
        if dialogo.exec():
            self.puxar_detalhes(dialogo.escolhidos())

    def puxar_detalhes(self, documento_ids) -> bool:
        """P.7k (DOC-18): os detalhes escolhidos entram nesta folha, separados por pavimento; o que não cabe vai para
        folhas de continuação criadas na hora («… 2», «… 3», mesmo conteúdo, formato e pavimento). Avisa as folhas
        criadas e os detalhes maiores que uma folha vazia."""
        from estructo.desenho import arvore_detalhes as ad
        ed = self.vista.edificio
        ids = list(documento_ids)
        if not ids:
            return False
        r = ad.puxar_com_continuacao(ed, self.folha_id, ids, self.vista.criterios)
        if r.novas:
            if self._criar_folhas is not None:
                if not self._criar_folhas(r.novas):
                    return False
            else:
                ed.folhas += r.novas
        ok = bool(not r.diferenca.vazia and self.vista.executar(r.diferenca))
        self.vista.redesenhar()
        nomes = {d.id: d.nome for d in ed.documentos}
        avisos = []
        if r.novas:
            avisos.append("Folhas de continuação criadas: " + ", ".join(f.titulo for f in r.novas) + ".")
        if r.nao_couberam:
            avisos.append("Maiores que uma folha vazia (não entraram): "
                          + ", ".join(nomes[i] for i in r.nao_couberam) + ".")
        avisos += [f"{nomes[i]} reduzido de 1:{a} para 1:{b}." for i, (a, b) in r.reduzidos.items()]
        self.avisos.setText("  •  ".join(avisos + self.vista.avisos()))
        self.avisos.setVisible(bool(avisos or self.vista.avisos()))
        return ok

    def salvar_folha(self) -> bool:
        """P.7k (DOC-18): a folha montada passa a «aguardando emissão» (a emitida segue a revisão, P.7g)."""
        from estructo.modelo.emissao import EM_EDICAO, salvar_folha
        folha = self.vista.folha
        if folha is None or folha.status != EM_EDICAO:
            self.avisos.setText(f"A folha está «{folha.status if folha else '—'}»: só a folha em edição passa a "
                                "aguardar emissão.")
            self.avisos.setVisible(True)
            return False
        if not self.vista.vistas():
            self.avisos.setText("A folha está vazia: puxe os detalhes antes de salvar.")
            self.avisos.setVisible(True)
            return False
        if not self._sem_conflitos("salvar"):
            return False
        ok = bool(self._gravar_salvar(self.folha_id)) if self._gravar_salvar is not None else salvar_folha(folha)
        self._atualizar()
        if ok:
            self.avisos.setText(f"Folha {folha.titulo} salva: aguardando emissão.")
            self.avisos.setVisible(True)
        return ok

    def sair_e_salvar(self) -> bool:
        """«Sair» (pedido de 26/11/2026 22h56 Cuiabá, antes «Sair e salvar»): a janela principal fecha a aba e, com
        alterações, pergunta antes (`perguntar_sair`) se salva ou descarta."""
        return bool(self._sair_e_salvar(self)) if self._sair_e_salvar is not None else False

    def precisa_salvar(self) -> bool:
        """Há o que salvar ao sair: alteração feita nesta aba (ainda não desfeita) ou a folha em edição já com
        desenhos (salvar a deixa aguardando emissão)."""
        from estructo.modelo.emissao import EM_EDICAO
        folha = self.vista.folha
        pendente = folha is not None and folha.status == EM_EDICAO and bool(self.vista.vistas())
        return self.alteracoes_feitas() > 0 or pendente

    def alteracoes_feitas(self) -> int:
        """Quantas ações desta aba ainda estão no desfazer (`registro`: a pilha e a ação de cada uma)."""
        return sum(1 for pilha, acao in getattr(self, "registro", [])
                   if any(pilha.command(k) is acao for k in range(pilha.index())))

    def perguntar_sair(self) -> str:
        """«salvar», «descartar» ou «cancelar». Os testes trocam esta função."""
        from PySide6.QtWidgets import QMessageBox
        folha = self.vista.folha
        caixa = QMessageBox(QMessageBox.Icon.Question, "Sair da folha",
                            f"Salvar a folha {folha.titulo if folha else ''} antes de sair?", parent=self)
        caixa.setInformativeText("Salvar grava o projeto e deixa a folha aguardando emissão. Descartar desfaz as "
                                 "alterações feitas nesta folha e fecha.")
        salvar = caixa.addButton("Salvar", QMessageBox.ButtonRole.AcceptRole)
        descartar = caixa.addButton("Descartar", QMessageBox.ButtonRole.DestructiveRole)
        caixa.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caixa.setDefaultButton(salvar)
        caixa.exec()
        clicado = caixa.clickedButton()
        return "salvar" if clicado is salvar else "descartar" if clicado is descartar else "cancelar"

    def descartar_alteracoes(self) -> int:
        """Desfaz as ações desta aba que ainda estão no desfazer, da última para a primeira. Devolve quantas. A que tem
        uma ação de fora da folha por cima fica: desfazê-la levaria a outra junto."""
        feitas = 0
        for pilha, acao in reversed(getattr(self, "registro", [])):
            if pilha.index() and pilha.command(pilha.index() - 1) is acao:
                pilha.undo()
                feitas += 1
        self.registro = []
        return feitas

    def _sem_conflitos(self, acao: str) -> bool:
        """Pedido de 25/11/2026: com desenho fora da prancha, sobreposto ou no carimbo, a folha não salva nem emite
        até o conflito ser resolvido; o aviso diz qual."""
        conflitos = self.vista.conflitos()
        if not conflitos:
            return True
        self.avisos.setText(f"Não é possível {acao}: resolva os conflitos da folha (em vermelho). " + " ".join(conflitos))
        self.avisos.setVisible(True)
        return False

    def _pedir_arquivo(self, formato: str) -> None:
        from PySide6.QtWidgets import QFileDialog
        filtro = "DXF (*.dxf)" if formato == "dxf" else "PDF (*.pdf)"
        caminho, _ = QFileDialog.getSaveFileName(self, f"Exportar a folha em {formato.upper()}",
                                                 self.nome_sugerido(formato), filtro)
        if caminho:
            self.exportar(caminho)

    def nome_sugerido(self, formato: str) -> str:
        """Pedido do Eng. Rodrigo (15/12/2026): a folha exportada sozinha recebe o código da prancha no nome, como na
        emissão (`emitir.nome_do_arquivo`: na nomenclatura do escritório, o próprio código, com o número no início,
        D-1300). Sem critérios de pranchas (ou código que não se monta), fica o título."""
        from estructo.desenho import emitir as emt
        v = self.vista
        try:
            return emt.nome_do_arquivo(v.projeto, v.edificio, v.folha, formato, v.criterios)
        except (AttributeError, KeyError, ValueError, IndexError):
            return f"{v.folha.titulo or 'folha'}.{formato}"

    def exportar(self, caminho: str) -> bool:
        """P.7f: a folha em DXF multiescala ou PDF vetorial, pela extensão do arquivo."""
        from estructo.desenho import saida_folha as sf
        v = self.vista
        try:
            if str(caminho).lower().endswith(".pdf"):
                sf.exportar_pdf(v.projeto, v.edificio, v.folha, caminho, v.criterios)
            else:
                sf.exportar_dxf(v.projeto, v.edificio, v.folha, caminho, v.criterios)
        except (OSError, ValueError) as erro:
            self.avisos.setText(f"Não foi possível exportar: {erro}")
            self.avisos.setVisible(True)
            return False
        self.avisos.setText(f"Folha exportada em {caminho}.")
        self.avisos.setVisible(True)
        return True

    def trocar_largura_corte(self, vista_id: str, fator: float) -> bool:
        """07/12/2026: «Largura do corte…» do menu da vista do corte esquemático."""
        return _trocar_largura_corte(self, vista_id, fator)

    def trocar_escala(self, texto: str) -> bool:
        vista_id = self.vista.selecionada
        try:
            n = int(str(texto).strip())
        except ValueError:
            return False
        v = next((x for x in self.vista.vistas() if x.id == vista_id), None)
        if v is None or n < 1 or n == v.escala:
            return False
        dif = fl.alterar_vista(self.vista.edificio, vista_id, escala=n)
        doc = next((d for d in self.vista.edificio.documentos if d.id == v.documento_id), None)
        from estructo.aplicacoes import metalica_escala as ms
        from estructo.desenho import chamada_detalhe as ch
        from estructo.desenho import perspectivas_folha as pf
        if doc is not None and ch.e_ampliado(doc):
            # 04/12/2026: o ampliado troca de escala com o título e a «ESCALA 1:N» (textos com a altura impressa)
            dif = ch.trocar_escala(self.vista.edificio, vista_id, n)
        elif doc is not None and self.refazer_metalica is not None and ms.tem_escala(doc):
            dif = self.refazer_metalica(doc, n)
            if dif is None:
                self.vista.redesenhar()                     # a caixa volta a mostrar a escala de antes
                return False
        elif doc is not None and (pf.e_perspectiva(doc) or pf.e_titulo(doc)):
            # 28/11/2026: a perspectiva troca de escala com o documento (textos com a mesma altura impressa)
            dif = pf.trocar_escala(self.vista.edificio, vista_id, n)
        elif doc is not None and plf.e_corte(doc) and self.refazer_corte is not None:
            # 04/12/2026: o corte é refeito na escala nova; o desenho muda de tamanho e os textos não
            try:
                dxf = self.refazer_corte(doc, n)
            except (ValueError, KeyError):
                dxf = None
            if dxf is not None:
                dif = plf.trocar_escala(self.vista.edificio, vista_id, n, dxf)
        elif doc is not None and plf.e_planta(doc) and self.refazer_planta is not None:
            # pedido de 27/11/2026 12h50: a planta é refeita na escala nova e os textos crescem na proporção
            try:
                dxf = self.refazer_planta(doc, n)
            except (ValueError, KeyError):
                dxf = None
            if dxf is not None:
                dif = plf.trocar_escala(self.vista.edificio, vista_id, n, dxf)
        ok = self.vista.executar(dif)
        self.vista.redesenhar()
        return bool(ok)


def _trocar_largura_corte(aba, vista_id: str, fator: float) -> bool:
    """07/12/2026: o corte esquemático da vista refeito mais fino (`fator` da largura), na mesma escala."""
    v = next((x for x in aba.vista.vistas() if x.id == vista_id), None)
    doc = next((d for d in aba.vista.edificio.documentos if v is not None and d.id == v.documento_id), None)
    if doc is None or not plf.e_corte(doc) or aba.refazer_corte is None:
        return False
    try:
        dxf = aba.refazer_corte(doc, v.escala, fator)
    except (ValueError, KeyError):
        return False
    ok = aba.vista.executar(plf.trocar_largura(aba.vista.edificio, vista_id, fator, dxf))
    aba.vista.redesenhar()
    return bool(ok)


class PainelPropriedadesFolha(QWidget):
    """Propriedades da folha (pedido de 14/11/2026): formato, carimbo, pavimento, pavimento de referência e
    elementos detalhados, só leitura (a lista de emissão edita); embaixo, a marcação vermelha de «Atualizar
    detalhamento» com o que mudou e o botão Atualizar e confirmar. A janela principal põe este painel no Propriedades."""

    def __init__(self, aba: AbaFolha) -> None:
        from PySide6.QtWidgets import QVBoxLayout as _V
        super().__init__()
        self.setObjectName("propriedadesFolha")
        self.aba = aba
        coluna = _V(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(2)
        self.corpo = QWidget()
        self._coluna_corpo = _V(self.corpo)
        self._coluna_corpo.setContentsMargins(0, 0, 0, 0)
        self._coluna_corpo.setSpacing(2)
        coluna.addWidget(self.corpo)
        coluna.addStretch(1)
        # a marcação vermelha: filha do painel, mas a janela põe-na fixa embaixo do Propriedades (fora da rolagem)
        self.sinal = QWidget(self)
        self.sinal.setObjectName("sinalAtualizar")
        self.sinal.setStyleSheet("#sinalAtualizar{background:#FDECEA; border:2px solid #C62828; border-radius:3px;}")
        caixa = _V(self.sinal)
        caixa.setContentsMargins(8, 6, 8, 6)
        self.sinal_texto = QLabel()
        self.sinal_texto.setObjectName("sinalAtualizarTexto")
        self.sinal_texto.setWordWrap(True)
        self.sinal_texto.setStyleSheet("color:#C62828; font-weight:600; border:none;")
        caixa.addWidget(self.sinal_texto)
        self.botao_atualizar = QPushButton("Atualizar e confirmar")
        self.botao_atualizar.setObjectName("atualizarDetalhamento")
        self.botao_atualizar.setToolTip("Gera a revisão seguinte da folha com a descrição dos elementos alterados; "
                                        "a folha fica aguardando emissão")
        caixa.addWidget(self.botao_atualizar)
        self.sinal.hide()
        self.botao_atualizar.clicked.connect(lambda: aba.atualizar_detalhamento())
        self.textos: dict[str, str] = {}
        self.elementos: list[str] = []
        self.links_erro: dict[str, str] = {}     # nome do detalhe com erro → endereço nos Relatórios

    def abrir_verificacao(self, endereco: str) -> None:
        abrir_relatorio_do_elemento(self, endereco)

    @fl.com_memoria      # E1 (11/12/2026): caixas dos documentos e relação do aço contadas uma vez
    def atualizar(self) -> None:
        from estructo.desenho.propriedades_folha import propriedades_da_folha
        from estructo_ui.inspector import GrupoRecolhivel
        vista = self.aba.vista
        folha = vista.folha
        p = propriedades_da_folha(vista.projeto, vista.edificio, folha, vista.criterios) if folha is not None else None
        try:
            assinatura = None if p is None else repr((p.grupos, p.elementos, p.com_erro, p.com_erro_ids, p.pendente,
                                                      p.aviso))
        except Exception:  # noqa: BLE001 (sem comparar, monta de novo)
            assinatura = None
        if assinatura is not None and assinatura == getattr(self, "_assinatura", None):
            return              # EM.10 (13/12/2026): o mesmo painel (cada comando na folha o montava de novo 2 a 4 vezes)
        self._assinatura = assinatura
        while self._coluna_corpo.count():
            item = self._coluna_corpo.takeAt(0)
            if item.widget() is not None:            # esconde já: o deleteLater só apaga no próximo ciclo
                item.widget().hide()
                item.widget().deleteLater()
        self.textos, self.elementos, self.links_erro = {}, [], {}
        if folha is None:
            self.sinal.setVisible(False)
            return
        for titulo, linhas in p.grupos:
            grupo = GrupoRecolhivel(titulo)
            for rotulo, valor in linhas:
                texto = QLabel(str(valor))
                texto.setWordWrap(True)
                texto.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                grupo.formulario.addRow(rotulo, texto)
                self.textos[rotulo if titulo == "Folha" else f"{titulo}.{rotulo}"] = str(valor)
            self._coluna_corpo.addWidget(grupo)
        grupo = GrupoRecolhivel("Elementos detalhados")
        if p.elementos:
            for nome, escala in p.elementos:
                rotulo = QLabel(f"{nome}  (1:{escala})")
                texto = f"{nome}  (1:{escala})"
                if nome in p.com_erro:                   # pedido de 25/11/2026: «(com erro)» ao lado do nome
                    texto += "  (com erro)"
                    rotulo.setText(texto)
                    rotulo.setStyleSheet(f"color:{COR_CONFLITO};")
                    rotulo.setToolTip(p.com_erro[nome])
                    eid = p.com_erro_ids.get(nome)
                    if eid:                              # pedido de 28/11/2026: o erro leva ao relatório de verificação
                        rotulo.setTextFormat(Qt.TextFormat.RichText)
                        rotulo.setText(f"{escape(nome)}&nbsp;&nbsp;(1:{escala})&nbsp;&nbsp;<a href='elemento/{eid}' "
                                       f"style='color:{COR_CONFLITO}'>(com erro) ver a verificação</a>")
                        rotulo.setToolTip(f"{p.com_erro[nome]}\nClique para abrir a verificação nos Relatórios")
                        rotulo.linkActivated.connect(self.abrir_verificacao)
                        self.links_erro[nome] = f"elemento/{eid}"
                grupo.formulario.addRow(rotulo)
                self.elementos.append(texto.replace(f"  (1:{escala})", ""))
        else:
            vazio = QLabel("Nenhum: arraste um detalhe da árvore ou use Inserir na folha.")
            vazio.setWordWrap(True)
            grupo.formulario.addRow(vazio)
        self._coluna_corpo.addWidget(grupo)
        self.sinal.setVisible(p.pendente)
        self.sinal_texto.setText(p.aviso)


def abrir_relatorio_do_elemento(widget, endereco: str) -> bool:
    """A página do elemento nos Relatórios (`elemento/<id>`), pela janela principal; falso fora dela."""
    principal = widget.window()
    abrir = getattr(principal, "mostrar_relatorios", None)
    if abrir is None:
        return False
    abrir(endereco)
    return True


class DialogoPuxarDetalhes(QDialog):
    """P.7k (DOC-18): escolher os detalhes que a folha puxa, por pavimento e categoria; os que já estão numa folha
    não aparecem. A ordem da lista é a da folha: pavimentos de cima para baixo, categoria e nome."""

    def __init__(self, edificio, pavimento_id: str = "", parent=None) -> None:
        from PySide6.QtWidgets import QDialogButtonBox, QFormLayout, QListWidget
        super().__init__(parent)
        self.setObjectName("dialogoPuxarDetalhes")
        self.setWindowTitle("Puxar detalhes para a folha")
        self.resize(520, 520)
        self.edificio = edificio
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.pavimento = QComboBox()
        self.pavimento.setObjectName("pavimentoPuxar")
        self.pavimento.addItem("Todos os pavimentos", "*")
        for p in sorted(edificio.pavimentos, key=lambda p: -p.cota):
            self.pavimento.addItem(p.nome, p.id)
        self.pavimento.addItem("Sem pavimento (edifício)", "")
        if pavimento_id and self.pavimento.findData(pavimento_id) >= 0:
            self.pavimento.setCurrentIndex(self.pavimento.findData(pavimento_id))
        self.categoria = QComboBox()
        self.categoria.setObjectName("categoriaPuxar")
        self.categoria.addItem("Todas", "*")
        for chave, rotulo in CATEGORIAS_PUXAR:
            self.categoria.addItem(rotulo, chave)
        form.addRow("Pavimento", self.pavimento)
        form.addRow("Categoria", self.categoria)
        coluna.addLayout(form)
        self.lista = QListWidget()
        self.lista.setObjectName("listaPuxar")
        coluna.addWidget(self.lista, 1)
        linha = QHBoxLayout()
        todos, nenhum = QPushButton("Marcar todos"), QPushButton("Desmarcar")
        linha.addWidget(todos)
        linha.addWidget(nenhum)
        linha.addStretch(1)
        coluna.addLayout(linha)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Puxar para a folha")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self.pavimento.currentIndexChanged.connect(lambda *_: self.listar())
        self.categoria.currentIndexChanged.connect(lambda *_: self.listar())
        todos.clicked.connect(lambda: self._marcar(True))
        nenhum.clicked.connect(lambda: self._marcar(False))
        self.listar()

    def listar(self) -> None:
        from PySide6.QtWidgets import QListWidgetItem

        from estructo.desenho import arvore_detalhes as ad
        pav, cat = self.pavimento.currentData(), self.categoria.currentData()
        detalhes = ad.detalhes_para_puxar(self.edificio, ad.TODOS if pav == "*" else pav,
                                          ad.TODOS if cat == "*" else cat)
        self.lista.clear()
        for d in detalhes:
            item = QListWidgetItem(f"{d.nome}   ({d.pavimento or 'Edifício'} • {d.descricao})")
            item.setData(Qt.ItemDataRole.UserRole, d.documento_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.lista.addItem(item)

    def _marcar(self, sim: bool) -> None:
        for k in range(self.lista.count()):
            self.lista.item(k).setCheckState(Qt.CheckState.Checked if sim else Qt.CheckState.Unchecked)

    def escolhidos(self) -> list[str]:
        return [self.lista.item(k).data(Qt.ItemDataRole.UserRole) for k in range(self.lista.count())
                if self.lista.item(k).checkState() == Qt.CheckState.Checked]


CATEGORIAS_PUXAR = (("vigas", "Vigas"), ("lajes", "Lajes e punção"), ("escadas", "Escadas"), ("pilares", "Pilares"),
                    ("fundacoes", "Fundações"), ("contencoes", "Contenções"), ("pre_moldados", "Pré-moldados"),
                    ("metalicas", "Estrutura metálica"), ("desenhos", "Desenhos"))


class BarraDobravel(QWidget):
    """A barra da folha em dois blocos (edição: documento, inserir, montar...; saída: escala, enquadrar, salvar,
    exportar, sair): lado a lado quando cabem na largura, um embaixo do outro quando não cabem. Os botões nunca ficam
    mais estreitos que o texto (pedido de 26/11/2026 22h15 Cuiabá)."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.caixa = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.caixa.setContentsMargins(6, 4, 6, 4)
        self.caixa.setSpacing(6)
        self.caixa.setSizeConstraint(QBoxLayout.SizeConstraint.SetNoConstraint)   # a largura mínima é a de um bloco
        self.edicao, self.saida = QWidget(self), QWidget(self)
        self.edicao.setObjectName("barraFolhaEdicao")
        self.saida.setObjectName("barraFolhaSaida")
        self.linha_edicao, self.linha_saida = QHBoxLayout(self.edicao), QHBoxLayout(self.saida)
        for l in (self.linha_edicao, self.linha_saida):
            l.setContentsMargins(0, 0, 0, 0)
        self.caixa.addWidget(self.edicao)
        self.caixa.addSpacing(16)                    # entre os blocos lado a lado (some em duas linhas)
        self._vao = self.caixa.itemAt(1).spacerItem()
        self.caixa.addWidget(self.saida, 1)

    def travar_larguras(self) -> None:
        """Botões e rótulos sem encolher abaixo do texto; o bloco da edição sem esticar."""
        for w in self.findChildren(QPushButton) + self.findChildren(QLabel):
            w.setSizePolicy(QSizePolicy.Policy.Minimum, w.sizePolicy().verticalPolicy())
        self.linha_edicao.addStretch(1)
        self._dobrar(self.width())

    def em_duas_linhas(self) -> bool:
        return self.caixa.direction() == QBoxLayout.Direction.TopToBottom

    def _largura_numa_linha(self) -> int:
        m = self.caixa.contentsMargins()
        return (self.edicao.minimumSizeHint().width() + self.saida.minimumSizeHint().width() + 16
                + 2 * self.caixa.spacing() + m.left() + m.right())

    def _dobrar(self, largura: int) -> None:
        direcao = (QBoxLayout.Direction.LeftToRight if largura >= self._largura_numa_linha()
                   else QBoxLayout.Direction.TopToBottom)
        if self.caixa.direction() != direcao:
            self.caixa.setDirection(direcao)
            vao = 16 if direcao == QBoxLayout.Direction.LeftToRight else 0
            self._vao.changeSize(vao, vao)
            self.caixa.invalidate()

    def minimumSizeHint(self):
        d = super().minimumSizeHint()
        m = self.caixa.contentsMargins()
        d.setWidth(max(self.edicao.minimumSizeHint().width(), self.saida.minimumSizeHint().width())
                   + m.left() + m.right())
        return d

    def resizeEvent(self, evento) -> None:
        self._dobrar(evento.size().width())
        super().resizeEvent(evento)
