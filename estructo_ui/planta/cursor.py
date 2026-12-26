"""Cursor, snaps, cliques e brilho de pré-seleção (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

import math
from PySide6.QtCore import QPointF
from PySide6.QtCore import QRectF
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtGui import QColor
from PySide6.QtGui import QFont
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import QGraphicsEllipseItem
from PySide6.QtWidgets import QGraphicsSimpleTextItem
from estructo import planta as pl
from estructo import unidades as un
from estructo.geometria import formas as fm
from estructo.geometria import snaps as sn
from estructo.geometria.poligonos import DENTRO as pg_DENTRO
from estructo.geometria.poligonos import ponto_no_poligono as pg_ponto_no_poligono
from estructo_ui.desenho2d.texto_romans import TextoCad
from estructo_ui.tema import CORES
from estructo_ui.tema import TIPOGRAFIA
from estructo_ui.planta.comum import (ALFA_BRILHO, ALFA_BRILHO_PILAR, ALFA_BRILHO_TITULO, COMANDOS_ANOTACAO, COMANDOS_COM_PARTE,
    COMANDOS_CHAMADA, COMANDOS_COTA, COMANDOS_DESENHO, FATOR_BRILHO_PILAR, LADO_MIN_BRILHO_PILAR_PX, RAIO_IMA_PX,
    Z, Z_ROTULO, _descendentes, _ident_do_item, _marcador,
    _pai_do_item)


# AT.1b: comprimento máximo do pedaço da ponta do trecho que acende no «Articular um trecho» (m)
PEDACO_PONTA_MAX = 1.00
# AT.1b: espessura (px) da linha que brilha sobre o eixo da ponta do trecho
BRILHO_EIXO_PX = 4.0


class CursorSnapsMixin:
    # --- cursor, snaps e cliques -----------------------------------------------------------------
    def definir_snaps(self, ligados) -> None:
        self.snaps_ligados = {t for t in sn.normalizar_ativos(ligados) if t in sn.TIPOS_SNAP}
        self.linhas_adquiridas = ()
        self._mostrar_ortogonal()

    def alternar_ortogonal(self) -> None:
        self.snaps_ligados ^= {"Ortogonal"}
        self._mostrar_ortogonal()
        self.snapsMudaram.emit(set(self.snaps_ligados))

    def _mostrar_ortogonal(self) -> None:
        self.botao_ortogonal.blockSignals(True)
        self.botao_ortogonal.setChecked("Ortogonal" in self.snaps_ligados)
        self.botao_ortogonal.blockSignals(False)

    def _ortogonal_do_botao(self, ligado: bool) -> None:
        if ligado != ("Ortogonal" in self.snaps_ligados):
            self.alternar_ortogonal()

    def definir_sistema_local(self, ligado: bool, angulo: float | None = None) -> None:
        """Liga o sistema local (e o ortogonal com ele, para lançar no alinhamento) ou volta a 0° e 90°."""
        if angulo is not None:
            self.angulo_local = float(angulo)
        self.sistema_local = ligado
        for w, v in ((self.botao_local, ligado), (self.angulo, None)):
            w.blockSignals(True)
            if v is not None:
                w.setChecked(v)
            w.blockSignals(False)
        self.angulo.blockSignals(True)
        self.angulo.setValue(self.angulo_local)
        self.angulo.setEnabled(ligado)
        self.angulo.blockSignals(False)
        if ligado and "Ortogonal" not in self.snaps_ligados:
            self.alternar_ortogonal()

    def _angulo_digitado(self, valor: float) -> None:
        self.angulo_local = float(valor)

    def resolver_ponto(self, pos) -> tuple[tuple[float, float], sn.Snap | None]:
        cursor = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        if self.comando in ("viga_viga", "ajustar_face"):   # J.15l3: escolhem a parte pelo cursor, sem snap
            return cursor, None
        if self.comando in ("eixo_horizontal", "eixo_vertical") and self.cliques_forma:
            ponto, snap = self._resolver_sem_restricao(pos, cursor)     # 09h04: o fim fica na direção do eixo
            x0, y0 = self.cliques_forma[0]
            return ((ponto[0], y0) if self.comando == "eixo_horizontal" else (x0, ponto[1])), snap
        return self._resolver_sem_restricao(pos, cursor)

    def _resolver_sem_restricao(self, pos, cursor):
        if self.comando == "viga":                      # PLA-46: captura magnética no pilar, pelo critério
            ima = pl.captura_no_pilar(self.figuras, cursor, RAIO_IMA_PX / self._escala,
                                      (self._opcoes_lancamento().get("captura") or "Vértice"))
            if ima is not None:
                return ima.ponto, ima
        refs, ativos = self._referencias_do_cursor(), self.snaps_ativos()
        if self.comando in COMANDOS_CHAMADA and not self.cliques_forma:
            # 13/12/2026 (Eng. Rodrigo): o 1º ponto é a origem da seta e captura nos osnaps; além dos ligados, o ponto
            # mais próximo de qualquer linha, para a seta encostar na face indicada
            ativos = ativos | {"Mais próximo"}
        if self.comando in ("hachura", "hachura_retangulo"):
            # 22/11/2026 20h48: «faces de viga, pilar, linhas e qualquer elemento na tela são capturáveis»: além das
            # capturas ligadas, o meio, a perpendicular e o ponto mais próximo de qualquer lado ou linha
            ativos = ativos | {"Ponto médio", "Perpendicular", "Mais próximo"}
        if self.na_posicao_da_cota():                   # J.15g3: alinhar pela cota vizinha ou por qualquer linha
            refs, ativos = self._referencias_com_cotas(refs), ativos | {sn.SOBRE_A_LINHA}
        return self.capturar(cursor, refs, self.ponto_de_referencia(), ativos)    # núcleo (P.1c)

    _cache_andamento: tuple = (None, None)
    _cache_cotas: tuple = (None, None)

    def na_posicao_da_cota(self) -> bool:
        """J.15g3: o próximo clique é a posição da linha de cota (o último ponto das cotas reta, angular e de arco; na
        cota contínua, só no primeiro elo)."""
        if self.comando not in COMANDOS_COTA or self.comando in ("cota_raio", "cota_diametro"):
            return False
        if self.comando == "cota_continua" and self.cadeia_cota is not None:
            return False
        return len(self.cliques_forma) == COMANDOS_ANOTACAO[self.comando][2] - 1

    def _referencias_com_cotas(self, refs):
        """As referências mais as linhas de cota das cotas do pavimento (para o snap Sobre a linha), guardadas até o
        próximo redesenho."""
        chave = (refs, id(getattr(self, "itens_desenho", None)))
        anterior = self._cache_cotas[0]
        if anterior is None or anterior[0] is not refs or anterior[1] != chave[1]:
            from estructo.desenho import cotas as ct
            mapa = self.mapa_de_ancoras()
            linhas = []
            for d in self._desenhos_visiveis():
                if d.tipo in ("Cota linear", "Cota alinhada"):
                    g = self.geometria_da_cota(d.tipo, ct.pontos_da_cota(d, mapa)[0], d.orientacao)
                    if g is not None and g.linhas:
                        linhas.append(g.linhas[0])
            self._cache_cotas = (chave, sn.somar(refs, sn.referencias(segmentos=linhas)))
        return self._cache_cotas[1]

    def pontos_em_andamento(self) -> list[tuple[float, float]]:
        """Vértices já clicados da poligonal em andamento (viga, bordo, abertura, contorno de laje, linha, polilinha)."""
        if self.comando in ("viga", "muro", "parede", "corte_piscina", "corrida", "cortina", "bordo", "abertura", "laje", "escada", "rampa", "pilar_inclinado"):
            return [tuple(p) for p in self.pontos_viga]
        if self.comando in ("linha", "polilinha", "hachura"):      # 22/11/2026: a hachura também (snap e C)
            return list(self.cliques_forma)
        return []

    def _referencias_do_cursor(self):
        """As referências da planta mais os vértices e trechos da poligonal em andamento (pedido de 10/11/2026
        00h11: snap na extremidade da linha, inclusive no primeiro ponto, para fechar a poligonal)."""
        andamento = self.pontos_em_andamento()
        if not andamento:
            return self.referencias
        chave = (self.referencias, tuple(andamento))
        if self._cache_andamento[0] is None or self._cache_andamento[0][0] is not chave[0] \
                or self._cache_andamento[0][1] != chave[1]:
            ref = self.referencias
            segs = [(andamento[i], andamento[i + 1]) for i in range(len(andamento) - 1)]
            self._cache_andamento = (chave, sn.somar(ref, sn.referencias(andamento, segs)))
        return self._cache_andamento[1]

    def fechar_poligonal(self) -> bool:
        """C (close, pedido de 10/11/2026 00h11): com três vértices ou mais, liga o último ao primeiro e conclui."""
        pontos = self.pontos_em_andamento()
        if len(pontos) < 3:
            return False
        primeiro, ultimo = tuple(pontos[0]), tuple(pontos[-1])
        ja_fechada = math.dist(primeiro, ultimo) <= 1e-9
        if ja_fechada:          # revisor m1: já clicou no primeiro; só conclui
            pontos = pontos[:-1]
            if self.comando in ("viga", "muro", "parede", "corrida", "cortina", "bordo", "abertura", "laje"):
                self.pontos_viga.pop()
            else:
                self.cliques_forma.pop()
            if len(pontos) < 3:
                return False
            ultimo = tuple(pontos[-1])
        if self.comando == "bordo":
            self.pontos_viga.append(primeiro)
            return self.concluir_viga()
        if self.comando in ("viga", "muro", "parede", "corrida", "cortina"):
            # revisor M1: o domínio não aceita viga em anel (nem muro, P.6c1); o trecho de fechamento vira uma viga própria
            if not self.concluir_viga():
                return False
            self.pontos_viga = [ultimo, primeiro]
            return self.concluir_viga()
        if self.comando == "abertura":
            return self.concluir_viga()                 # a abertura já é um polígono fechado
        if self.comando == "laje":
            return self.confirmar_vazio()
        if self.comando == "hachura":
            self.cliques_forma = [tuple(q) for q in pontos]
            return self.concluir_hachura()
        if not ja_fechada:                              # linha e polilinha: o trecho do último ao primeiro
            self.linhas_temporarias.append((ultimo, primeiro))
            self.referencias = self._referencias_com_linhas()
            self.redesenhar_linhas()
        self.cliques_forma, self.base = [], None
        self._atualizar_marcador()
        return True

    def sem_pilares(self, caminho: QPainterPath) -> QPainterPath:
        """O caminho sem a seção dos pilares do pavimento ativo (os pilares ficam por cima do trecho realçado)."""
        recorte = QPainterPath()
        caixa = caminho.boundingRect()
        for f in self.figuras:
            if f.camada == "ativo" and f.tipo == "Pilar":
                for anel in f.contornos:
                    secao = QPainterPath()
                    secao.addPolygon(QPolygonF([QPointF(*p) for p in anel]))
                    secao.closeSubpath()
                    if secao.boundingRect().intersects(caixa):
                        recorte = recorte.united(secao)
        return caminho if recorte.isEmpty() else caminho.subtracted(recorte)

    # --- comandos transparentes (13/12/2026, como no TQS V26: rodam no meio de um comando e devolvem o comando) --------
    TRANSPARENTES = {
        "janela": "(Transparente) Janela por 2 pontos: clique o primeiro canto",
        "deslocar": "(Transparente) Deslocamento de janela: clique o ponto de origem",
    }

    def comando_transparente(self, tipo: str) -> None:
        """F8 janela por 2 pontos, Shift+F8 janela total, Ctrl+F8 janela anterior, Alt+F8 deslocamento de janela e
        F11 afastar 0,5×. Não mexem no comando em andamento (pontos, prévia, figura presa ao cursor): só na vista. Os
        de dois cliques consomem os cliques deles; depois o comando volta a pedir o que pedia."""
        if tipo in self.TRANSPARENTES:
            self.transparente = {"tipo": tipo, "pontos": []}
            self.cursorMudou.emit(self.TRANSPARENTES[tipo])
            return
        if tipo == "anterior":
            if not self.vistas_anteriores:
                self.cursorMudou.emit("(Transparente) Janela anterior: não há janela anterior")
                return
            self.restaurar_vista(self.vistas_anteriores.pop())
        elif tipo == "total":
            self._guardar_vista()
            self.enquadrar()
        elif tipo == "afastar":
            self._guardar_vista()
            escala, centro = self.estado_da_vista()
            self.restaurar_vista((escala * 0.5, centro))
        self._fim_do_transparente()

    def _guardar_vista(self) -> None:
        self.vistas_anteriores.append(self.estado_da_vista())
        del self.vistas_anteriores[:-20]

    def _fim_do_transparente(self) -> None:
        self.transparente = None
        self.caixa_selecao.setVisible(False)
        self.cursorMudou.emit("(Transparente) concluído: o comando continua" if self.comando is not None
                              else "(Transparente) concluído")

    def _clique_transparente(self, pos) -> None:
        ponto = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        pts = self.transparente["pontos"]
        pts.append(ponto)
        if len(pts) < 2:
            self.cursorMudou.emit("(Transparente) clique o segundo canto" if self.transparente["tipo"] == "janela"
                                  else "(Transparente) clique o ponto de destino")
            return
        (x0, y0), (x1, y1) = pts
        if self.transparente["tipo"] == "janela":
            if abs(x1 - x0) > 1e-9 and abs(y1 - y0) > 1e-9:
                self._guardar_vista()
                self.enquadrar(margem=0.0, caixa=(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
        else:
            self._guardar_vista()
            escala, (cx, cy) = self.estado_da_vista()
            self.restaurar_vista((escala, (cx - (x1 - x0), cy - (y1 - y0))))
        self._fim_do_transparente()

    def _esticar_transparente(self, pos) -> None:
        """A janela do F8 acompanha o cursor depois do primeiro canto."""
        t = self.transparente
        if t["tipo"] != "janela" or len(t["pontos"]) != 1:
            return
        a = t["pontos"][0]
        b = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        self.pintar_caixa(self.caixa_selecao, QRectF(QPointF(*a), QPointF(*b)).normalized(), True, CORES.selecao_vista)

    def mover_cursor(self, pos) -> None:
        self.cursor_na_planta = True
        self._ultimo_pixel = (float(pos.x()), float(pos.y()))   # IU.F88: o ponto do cursor depois de zoom ou arrasto
        if self.transparente is not None:
            self._esticar_transparente(pos)
        self._esticar_linha_erro(pos)
        if self._ponto_digitado is not None and self.comando is not None and self.entrada.text():
            return                                      # 18h36: a prévia fica na coordenada digitada
        if self.comando is None and not self._grip_pendente_vale() \
                and getattr(self, "_arrasto_vertice", None) is None:
            # pedido do Eng. Rodrigo (04/12/2026 19h41 Cuiabá): só com o Selecionar ativo não há captura; o cursor é o
            # ponto do mouse (o marcador some e o movimento fica leve). Grip e arrasto de vértice continuam capturando
            self.ponto_cursor, self.ultimo_snap = self._modelo_no_pixel(float(pos.x()), float(pos.y())), None
        else:
            self.ponto_cursor, self.ultimo_snap = self.resolver_ponto(pos)
        self._brilho_dos_grips(pos)
        if self.comando is None and self._grip_pendente_vale():
            self._previa_do_grip(*self._grip_pendente, self.ponto_cursor)
        self._atualizar_marcador()
        self.atualizar_brilho(pos)

    # --- J.15l: brilho de pré-seleção ----------------------------------------------------------------
    @property
    def comando(self) -> str | None:
        return self.__dict__.get("_comando_atual")

    @comando.setter
    def comando(self, valor: str | None) -> None:
        self.__dict__["_comando_atual"] = valor
        if valor is not None and "brilho" in self.__dict__:   # comando começou (até pelo teclado): o brilho some
            self.apagar_brilho()

    def apagar_brilho(self) -> None:
        self.brilho_id = ""
        self.brilho.setVisible(False)

    def atualizar_brilho(self, pos) -> None:
        """Brilho de seleção (pedidos de 11/11/2026 02h08–02h13 e 02h55; referência: "Brilho de seleção" do TQS V22):
        no Selecionar, o elemento estrutural que o clique escolheria (`elemento_em`, a mesma regra) brilha: a viga e a
        laje preenchidas em claro; o pilar com um retângulo claro menor por dentro. Elementos de desenho (linhas,
        textos, cotas) não brilham: só se escolhem pelo clique ou pela caixa. Some quando o cursor se afasta."""
        if self.comando in COMANDOS_COM_PARTE and not self.modo_plotagem:
            self._brilho_da_parte(pos)                  # J.15l3: a parte que o comando vai mudar
            return
        if self.comando is not None or self.modo_plotagem or getattr(self, "_arrasto_vertice", None) is not None:
            self.apagar_brilho()
            return
        with self._uma_consulta_por_pixel():             # IU.F115: título e elemento com uma consulta à cena
            titulo = self._titulo_no_pixel(pos)
            ident = self.elemento_em(pos) if titulo is None else ""
        if titulo is not None:                          # pedido de 11/11/2026 18h27: título = retângulo pontilhado
            ident, caminho = titulo
            if "titulo:" + ident == self.brilho_id and self.brilho.isVisible():
                return
            cor = QColor("#FFFFFF" if self.fundo_e_escuro() else CORES.petroleo)
            cor.setAlpha(ALFA_BRILHO_TITULO)
            self.brilho_pontilhado(self.brilho, caminho, Z_ROTULO + 0.1, cor)
            self.brilho_id = "titulo:" + ident
            return
        figura = next((f for f in self.figuras if f.elemento_id == ident and f.camada == "ativo"
                       and f.tipo in ("Pilar", "Viga", "Laje", "Abertura")), None) if ident else None
        if figura is None and ident in self.contornos_furo_viga:
            # pedido de 11/11/2026 19h30: o furo de viga também brilha (o quadro preenchido em claro)
            if ident == self.brilho_id and self.brilho.isVisible():
                return
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF([QPointF(*p) for p in self.contornos_furo_viga[ident]]))
            caminho.closeSubpath()
            self._pintar_brilho(caminho, Z_ROTULO - 0.05, ident)
            return
        if figura is None:
            self.apagar_brilho()
            return
        trecho = self.trecho_do_clique(ident, pos) if figura.tipo == "Viga" else None
        if trecho is not None:                          # 13/12/2026 (TQS V26): na face do vão, só o trecho brilha
            if ident == self.brilho_id and getattr(self, "brilho_trecho", None) == trecho and self.brilho.isVisible():
                return
            poligono = self.poligono_do_trecho(ident, trecho)
            if poligono:
                caminho = QPainterPath()
                caminho.addPolygon(QPolygonF([QPointF(*p) for p in poligono]))
                caminho.closeSubpath()
                self._pintar_brilho(self.sem_pilares(caminho), Z["Viga"] + 0.25, ident)
                self.brilho_trecho = trecho             # o id do brilho continua o da viga (o Enter a escolhe)
                return
        if ident == self.brilho_id and getattr(self, "brilho_trecho", None) is None and self.brilho.isVisible():
            return
        caminho = QPainterPath()
        caminho.setFillRule(Qt.FillRule.OddEvenFill)
        if figura.tipo == "Pilar":                    # retângulo menor, no centro do pilar
            anel = figura.contornos[0]
            cx = sum(p[0] for p in anel) / len(anel)
            cy = sum(p[1] for p in anel) / len(anel)
            lado_px = min(max(p[0] for p in anel) - min(p[0] for p in anel),
                          max(p[1] for p in anel) - min(p[1] for p in anel)) * self.escala()
            fator = min(1.0, max(FATOR_BRILHO_PILAR, LADO_MIN_BRILHO_PILAR_PX / lado_px)) if lado_px > 0 \
                else FATOR_BRILHO_PILAR
            menor = [(cx + (x - cx) * fator, cy + (y - cy) * fator) for x, y in anel]
            caminho.addPolygon(QPolygonF([QPointF(*p) for p in menor]))
            caminho.closeSubpath()
        else:
            for anel in (*figura.contornos, *figura.furos):
                caminho.addPolygon(QPolygonF([QPointF(*p) for p in anel]))
                caminho.closeSubpath()
            # pedido de 11/11/2026 09h05: o brilho contorna o que fica por cima (a laje, as vigas e os pilares; a viga,
            # os pilares): não pinta a seção deles
            por_cima = ("Viga", "Pilar") if figura.tipo == "Laje" else ("Pilar",)
            recorte = QPainterPath()
            for f in self.figuras:
                if f.camada == "ativo" and f.tipo in por_cima and f.elemento_id != ident:
                    for anel in f.contornos:            # a viga cortada nos pilares tem vários trechos
                        secao = QPainterPath()
                        secao.addPolygon(QPolygonF([QPointF(*p) for p in anel]))
                        secao.closeSubpath()
                        if secao.boundingRect().intersects(caminho.boundingRect()):
                            recorte = recorte.united(secao)     # união: anéis em sentidos opostos não se anulam
            if not recorte.isEmpty():
                caminho = caminho.subtracted(recorte)
        # logo acima do preenchimento do próprio elemento e abaixo do que vem depois dele (eixo das vigas, vigas sobre a
        # laje, pilares sobre a viga): o brilho não apaga as linhas por onde passa (pedido de 11/11/2026 08h59)
        self._pintar_brilho(caminho, Z[figura.tipo] + 0.25, ident, ciano=figura.tipo == "Pilar")

    def _pintar_brilho(self, caminho, z: float, ident: str, ciano: bool = False) -> None:
        """Brilho cheio, claro (branco no fundo escuro, petróleo no claro); no pilar, ciano (pedidos de 11/11/2026
        19h17 e 19h29: só no pilar)."""
        cor = QColor("#FFFFFF" if self.fundo_e_escuro() else CORES.petroleo)   # IU.F88: o pilar também (TQS)
        cor.setAlpha(ALFA_BRILHO_PILAR if ciano else ALFA_BRILHO)
        self.brilho_cheio(self.brilho, caminho, z, cor)
        self.brilho_id = ident
        self.brilho_trecho = None                       # o vão da viga que brilha (só na face de um vão)

    def _titulo_no_pixel(self, pos):
        """Pedido de 11/11/2026 18h27: o cursor sobre o título de um elemento (pilar, viga, laje, fundação, marca de
        nível, furo de viga) → (id, retângulo em volta do texto, na rotação dele); senão None. O retângulo é o da
        união dos textos visíveis do título, com uma folga de 15 % da altura da linha."""
        px, py = round(pos.x()), round(pos.y())
        candidatos = [i for i in self.canvas.items(px, py) if _ident_do_item(i)]
        if not candidatos:
            # IU.F88: o vão entre as letras do título também mostra a caixa (só onde nada mais se escolhe)
            ponto = self.canvas.mapToScene(px, py)
            na_caixa = self.cena.items(ponto, Qt.ItemSelectionMode.IntersectsItemBoundingRect,
                                       Qt.SortOrder.DescendingOrder, self.canvas.transform())
            perto = [i for i in na_caixa if _ident_do_item(i) and self.rotulos.get(_ident_do_item(i)) is i
                     and hasattr(i, "caixa_das_letras") and i.caixa_das_letras().contains(i.mapFromScene(ponto))]
            candidatos = perto + candidatos if perto else candidatos
        if not candidatos:
            return None
        topo = candidatos[0]
        estruturais = self._ids_estruturais()           # IU.F88: a cota por cima não esconde o título do pilar
        if _ident_do_item(topo) not in estruturais:
            topo = next((i for i in candidatos if _ident_do_item(i) in estruturais), topo)
        ident = _ident_do_item(topo)
        if not self.passa_no_filtro(ident):
            return None
        quadro, item = None, topo
        while item is not None:
            if self.rotulos.get(ident) is item or item.data(1) in ("furo_viga", "consolo"):
                quadro = item
                break
            item = _pai_do_item(item)
        if quadro is None or (quadro.data(1) in ("furo_viga", "consolo") and not isinstance(topo, QGraphicsSimpleTextItem)):
            return None                                 # no furo, só o texto é título (o X é o furo)
        # IU.F88 (Rodrigo, 14/12/2026 03h46 UTC): a caixa enquadra só o título (P1, V4, L1), sem a dimensão (seção, h=12)
        # nem o desnível, como no TQS; no furo de viga, o quadro é o grupo dos textos dele
        partes = (quadro,) if self.rotulos.get(ident) is quadro else (quadro, *_descendentes(quadro))
        textos = [t for t in partes if isinstance(t, QGraphicsSimpleTextItem) and t.isVisible() and t.text().strip()]
        if not textos:
            return None
        def letras(t):                                  # IU.F88: a caixa justa das letras (Romans)
            return quadro.mapFromItem(t, t.caixa_das_letras() if hasattr(t, "caixa_das_letras")
                                      else t.boundingRect()).boundingRect()
        caixa = QRectF()
        for t in textos:
            caixa = caixa.united(letras(t))
        folga = 0.3 * min(letras(t).height() for t in textos)
        caminho = QPainterPath()
        caminho.addPolygon(quadro.mapToScene(caixa.adjusted(-folga, -folga, folga, folga)))
        caminho.closeSubpath()
        return ident, caminho

    def titulo_sobre_vazio(self, ponto) -> bool:
        """J.15p (C-08): o ponto está sobre uma abertura (shaft) ou um furo de laje do pavimento ativo (borda conta)."""
        from estructo.geometria import poligonos as pg
        for f in self.figuras:
            if f.camada != "ativo":
                continue
            aneis = f.contornos if f.tipo == "Abertura" else (f.furos if f.tipo == "Laje" else ())
            if any(len(c) >= 3 and pg.ponto_no_poligono(tuple(ponto), c) != pg.FORA for c in aneis):
                return True
        return False

    def partes_do_comando(self, ponto) -> list[tuple[float, float]] | None:
        """J.15l3 (pedido de 02h22, referência "Brilho de seleção" do TQS V22): nos comandos que escolhem a parte de
        uma viga ou pilar, o polígono da parte que o clique em `ponto` escolheria (m), ou None.
        - Viga × viga, 1º clique: o pedaço da ponta da viga mais perto (até 1/3 do trecho final, no máximo 50 cm);
          2º clique: o trecho da outra viga mais perto.
        - Ajustar face, 1º clique: a face da viga mais perto do cursor; 2º: a face do pilar ou viga mais perto.
        - Dividir: a linha do corte, de face a face."""
        from estructo.geometria import poligonos as pg
        from estructo.geometria.solidos import faixa_viga
        from estructo.planta import aresta_mais_proxima
        if self.edificio is None:
            return None
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return None
        n_clique = len(self.cliques_forma)
        espessura = max(math.dist(self._modelo_no_pixel(0.0, 0.0), self._modelo_no_pixel(3.0, 0.0)), 1e-4)

        def faixa_fina(a, b):
            c = math.dist(a, b)
            if c <= 1e-9:
                return None
            nx, ny = -(b[1] - a[1]) / c * espessura / 2, (b[0] - a[0]) / c * espessura / 2
            return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]

        def viga_perto(fora=()):
            perto = []
            for v in pav.vigas:
                if v.id in fora or len(v.pontos) < 2:
                    continue
                for a, b in zip(v.pontos, v.pontos[1:]):
                    d = pg.distancia_ponto_segmento(ponto, tuple(a), tuple(b)) - (v.b / 2 + abs(v.excentricidade))
                    perto.append((d, v, (tuple(a), tuple(b))))
            perto = [x for x in perto if x[0] <= 0.10]
            return min(perto, key=lambda x: x[0])[1:] if perto else (None, None)

        if self.comando == "viga_viga":
            v, trecho = viga_perto(fora=self._ids_do_primeiro_clique())
            if v is None:
                return None
            if n_clique == 0:
                pts = [tuple(q) for q in v.pontos]
                fim, antes = (pts[0], pts[1]) if math.dist(pts[0], ponto) <= math.dist(pts[-1], ponto) else (pts[-1], pts[-2])
                c = math.dist(fim, antes)
                if c <= 1e-9:
                    return None
                comp = min(c / 3, 0.5)
                inicio = (fim[0] + (antes[0] - fim[0]) * comp / c, fim[1] + (antes[1] - fim[1]) * comp / c)
                return list(faixa_viga(inicio, fim, v.b, v.alinhamento, v.excentricidade))
            return list(faixa_viga(trecho[0], trecho[1], v.b, v.alinhamento, v.excentricidade))
        if self.comando == "dividir_viga":
            v, trecho = viga_perto()
            if v is None:
                return None
            a, b = trecho
            c = math.dist(a, b)
            u = max(0.0, min(1.0, ((ponto[0] - a[0]) * (b[0] - a[0]) + (ponto[1] - a[1]) * (b[1] - a[1])) / (c * c)))
            q = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
            faixa = faixa_viga(a, b, v.b, v.alinhamento, v.excentricidade)
            n = (-(b[1] - a[1]) / c, (b[0] - a[0]) / c)
            lados = [(p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1] for p in faixa]
            return faixa_fina((q[0] + n[0] * min(lados), q[1] + n[1] * min(lados)),
                              (q[0] + n[0] * max(lados), q[1] + n[1] * max(lados)))
        if self.comando in ("articular_trecho", "ligacao_9062"):
            v, _trecho = viga_perto()
            if v is None:
                self.brilho_ponta = None
                return None
            return self._pedaco_da_ponta(pav, v, ponto)
        if self.comando == "ajustar_face":
            if n_clique == 0:
                v, trecho = viga_perto()
                if v is None:
                    return None
                faixa = list(faixa_viga(trecho[0], trecho[1], v.b, v.alinhamento, v.excentricidade))
                a, b = trecho
                faces = [(p, q) for p, q in zip(faixa, faixa[1:] + faixa[:1])
                         if abs((q[0] - p[0]) * (b[1] - a[1]) - (q[1] - p[1]) * (b[0] - a[0])) < 1e-9]
                if not faces:
                    return None
                face = min(faces, key=lambda f: pg.distancia_ponto_segmento(ponto, *f))
                return faixa_fina(*face)
            fora = self._ids_do_primeiro_clique()
            achadas = [f for f in self.figuras if f.tipo in ("Pilar", "Viga") and f.camada == "ativo"
                       and f.elemento_id not in fora and f.contornos
                       and any(len(c) >= 3 and pg.ponto_no_poligono(ponto, c) != pg.FORA for c in f.contornos)]
            if not achadas:
                return None
            aresta = aresta_mais_proxima(achadas[0].contornos, ponto)
            return faixa_fina(*aresta) if aresta else None
        return None

    def _pedaco_da_ponta(self, pav, v, ponto) -> list[tuple[float, float]] | None:
        """AT.1b (pedido do Eng. Rodrigo, 14/12/2026, como o TQS V26): no «Articular um trecho», o cursor perto do apoio
        acende só o EIXO do pedaço do trecho junto dele, do lado em que está (`articulacao_trecho.ponta_do_trecho`, a mesma
        escolha do clique): do apoio até 20 % do vão, no máximo `PEDACO_PONTA_MAX` m (sem a seção do pilar). Guarda `brilho_ponta` = (viga,
        s, lado)."""
        from estructo.analitico import articulacao as art
        from estructo.geometria import poligonos as pg
        from estructo.modelo import articulacao_trecho as at
        pts = [tuple(map(float, q)) for q in v.pontos]
        total = pg.comprimento(pts)
        s, lado = at.ponta_do_trecho(self.edificio, v.id, ponto)
        vao = art.vao_do_trecho(s, lado, at.apoios_da_viga(self.edificio, pav.id, v), total)
        comp = min(0.2 * vao, PEDACO_PONTA_MAX)
        if comp <= 1e-6:
            self.brilho_ponta = None
            return None
        s0, s1 = (s, min(s + comp, total)) if lado == "inicio" else (max(s - comp, 0.0), s)

        def no_eixo(x):
            for a, b in zip(pts, pts[1:]):
                c = math.dist(a, b)
                if x <= c + 1e-9 and c > 0:
                    t = x / c
                    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                x -= c
            return pts[-1]
        self.brilho_ponta = (v.id, s, lado)
        # Eng. Rodrigo (14/12/2026): só o eixo brilha, numa faixa fina de BRILHO_EIXO_PX px sobre o eixo
        a, b = no_eixo(s0), no_eixo(s1)
        c = math.dist(a, b)
        meia = max(math.dist(self._modelo_no_pixel(0.0, 0.0), self._modelo_no_pixel(BRILHO_EIXO_PX, 0.0)), 1e-4) / 2
        nx, ny = -(b[1] - a[1]) / c * meia, (b[0] - a[0]) / c * meia
        return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]

    def _ids_do_primeiro_clique(self) -> tuple[str, ...]:
        """A viga do primeiro clique do comando (fica de fora no segundo)."""
        if not self.cliques_forma or self.edificio is None:
            return ()
        from estructo.geometria import poligonos as pg
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        q = self.cliques_forma[0]
        perto = [(min(pg.distancia_ponto_segmento(q, tuple(a), tuple(b)) for a, b in zip(v.pontos, v.pontos[1:]))
                  - (v.b / 2 + abs(v.excentricidade)), v.id) for v in (pav.vigas if pav else ()) if len(v.pontos) > 1]
        perto = [x for x in perto if x[0] <= 0.10]
        return (min(perto)[1],) if perto else ()

    def _brilho_da_parte(self, pos) -> None:
        self.brilho_id = ""                             # o J.15l2 só usa o brilho do Selecionar
        ponto = self.ponto_cursor if self.ponto_cursor is not None else self._modelo_no_pixel(pos.x(), pos.y())
        poligono = self.partes_do_comando(tuple(ponto))
        if not poligono:
            self.brilho.setVisible(False)
            return
        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF([QPointF(*p) for p in poligono]))
        caminho.closeSubpath()
        if self.comando in ("articular_trecho", "ligacao_9062"):          # AT.1b: a ponta do trecho acende da face do pilar em diante
            caminho = self.sem_pilares(caminho)
        cor = QColor("#FFFFFF" if self.fundo_e_escuro() else CORES.petroleo)
        cor.setAlpha(min(255, ALFA_BRILHO * 2))
        self.brilho.setPen(QPen(Qt.PenStyle.NoPen))     # revisão J.16: não herda o pontilhado do título
        self.brilho.setBrush(QBrush(cor))
        self.brilho.setPath(caminho)
        self.brilho.setZValue(Z_ROTULO - 0.6)          # a parte do comando fica por cima de tudo
        self.brilho.setVisible(True)

    def _circulo_desnivel(self, pai, desnivel: float, fonte: QFont, x: float, y_centro: float) -> float:
        """Círculo com o desnível em cm (positivo: topo acima do nível da planta), à direita de x; devolve a largura."""
        texto = TextoCad(f"{desnivel * 100:.4g}", pai)
        texto.setFont(fonte)
        texto.setBrush(QColor(self.cores["titulo"]))
        lt, at = texto.boundingRect().width(), texto.boundingRect().height()
        r = max(lt, at) / 2 + 3
        circulo = QGraphicsEllipseItem(x, y_centro - r, 2 * r, 2 * r, pai)
        # 05/12/2026 (Eng. Rodrigo, estilo de plotagem): o círculo do desnível em linha fina (1 px, não engrossa com o
        # tamanho do texto); no DXF segue a pena da dimensão
        fina = QPen(QColor(self.cores["titulo"]), 1.0)
        fina.setCosmetic(True)
        circulo.setPen(fina)
        circulo.setData(1, "circulo_desnivel")
        texto.setPos(x + r - lt / 2, y_centro - at / 2)
        texto.setData(1, "desnivel")
        return 2 * r

    def _texto_nivel_corte(self, nivel: float) -> str:
        """Texto do símbolo de nível no corte, como no bloco do Eng. Rodrigo: "N: +5,02m"."""
        unidade = un.unidade_de_apresentacao("comprimento")
        return f"N: {'+' if nivel >= -5e-4 else ''}{self._formatar(nivel)}{unidade}".replace("+-", "-")

    def _nivel(self, nivel: float) -> str:
        unidade = un.unidade_de_apresentacao("comprimento")
        return f"{'+' if nivel >= -5e-4 else ''}{self._formatar(nivel)} {unidade}".replace("+-", "-")

    def _atualizar_marcador(self) -> None:
        unidade = un.unidade_de_apresentacao("coordenada")
        eco = getattr(self, "eco_entrada", None)
        if eco is not None and eco.isVisible():          # 20/12/2026: o quadro do texto digitado segue a prévia
            self._posicionar_eco_entrada()
        self._desenhar_previa()
        if self.ponto_cursor is None:
            self._texto("")
            self.marcador.setVisible(False)
            self.elastico.setVisible(False)
            return
        x, y = self.ponto_cursor
        if self.coordenadas_compartilhadas:              # J.19c: a coordenada no sistema compartilhado
            x, y = self.referencial.compartilhada((x, y))
        texto = f"X = {self._formatar_coordenada(x)}   Y = {self._formatar_coordenada(y)} {unidade}"
        if self.coordenadas_compartilhadas:
            texto += " (compartilhada)"
        if self.ultimo_snap is not None:
            texto += f"   • {self.ultimo_snap.tipo}"
        ref = self.ponto_de_referencia()
        if ref is not None:
            texto += f"   d = {self._formatar_coordenada(math.dist(ref, self.ponto_cursor))} {unidade}"
        elif self.medida is not None:
            texto += f"   medida: {self._formatar_coordenada(self.medida)} {unidade}"
        self._texto(texto.strip())
        caneta = QPen(QColor(self.cor_do_marcador()), 1.6)
        caneta.setCosmetic(True)
        self.marcador.setPen(caneta)
        if self.ultimo_snap is not None:
            self.marcador.setPath(_marcador(self.ultimo_snap.tipo))
            self.marcador.setPos(*self.ultimo_snap.ponto)
            self.marcador.setVisible(True)
        else:
            self.marcador.setVisible(False)
        self._mostrar_leitura(ref)
        # IU.F88 (Rodrigo, 14/12/2026 03h46 UTC): no Mover flutuante, como no TQS, sem a linha elástica presa à origem
        # (a cópia idêntica no cursor já mostra o deslocamento)
        # 13/12/2026: a chamada já traz a própria linha
        # 20/12/2026: a nuvem de revisão mostra os próprios arcos até o cursor, sem a diagonal
        if ref is not None and not self.previa_chamada.isVisible() and not (
                self.comando == "nuvem" and self.previa_cheia.isVisible()) \
                and not (self.comando == "mover" and self.mover_flutuante):   # no Mover por dois pontos (F), fica
            linha = QPainterPath()
            linha.moveTo(*ref)
            linha.lineTo(*self.ponto_cursor)
            self.elastico.setPath(linha)
            elastico = QPen(QColor(self.cor_do_marcador()), 1.0, Qt.PenStyle.DashLine)
            elastico.setCosmetic(True)
            self.elastico.setPen(elastico)
            self.elastico.setVisible(True)
        else:
            self.elastico.setVisible(False)

    def ponto_de_referencia(self) -> tuple[float, float] | None:
        """De onde contam a linha tracejada, a leitura junto ao ponteiro e a distância digitada: o ponto de referência
        (A ou F), senão o ponto base do comando; no Colar, o ponto base da cópia (onde estava o original)."""
        if self.referencia is not None:
            return self.referencia
        if self.base is not None:
            return self.base
        if self.comando == "colar" and self.base_moveis is not None:
            return tuple(self.base_moveis)
        grip = None
        if self.comando is None:
            grip = self._arrasto_vertice or (self._grip_pendente if self._grip_pendente_vale() else None)
        if grip is not None:                            # 11/11/2026 19h34: o grip anda com o ortogonal a partir dele
            return tuple(grip[2][grip[1]])
        return None

    def _mostrar_leitura(self, ref) -> None:
        if ref is None or self.ponto_cursor is None or self.comando is None:
            self.leitura.setVisible(False)
            return
        dist, dx, dy, ang = self.leitura_relativa(ref, self.ponto_cursor)
        cm = lambda v: un.formatar_numero(v * 100.0, 1)        # noqa: E731 (pedido de 23h07: em centímetros)
        # pedido de 23h08: empilhado (DIST, DX, DY, ANG), estilo de texto Standard
        self.leitura_texto.setText(f"DIST {cm(dist)} cm\nDX {cm(dx)} cm\nDY {cm(dy)} cm\n"
                                   f"ANG {un.formatar_numero(ang, 1)}°")
        fonte = QFont("Arial")                                  # estilo Standard: Arial, peso normal, sem itálico
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setWeight(QFont.Weight.Normal)
        fonte.setItalic(False)
        # pedido de 11/11/2026: do tamanho da letra do painel de propriedades (TIPOGRAFIA.tamanho_base_pt, 9 pt) e sem o quadro
        fonte.setPointSizeF(float(TIPOGRAFIA.tamanho_base_pt))
        self.leitura_texto.setFont(fonte)
        self.leitura_texto.setBrush(QColor(self.cor_do_marcador()))
        caixa = self.leitura_texto.boundingRect()
        self.leitura_texto.setPos(14 + 3, 14 + 1)          # abaixo e à direita do ponteiro, em pixels
        self.leitura.setRect(QRectF(14, 14, caixa.width() + 6, caixa.height() + 2))
        self.leitura.setBrush(Qt.BrushStyle.NoBrush)
        self.leitura.setPen(QPen(Qt.PenStyle.NoPen))
        self.leitura.setPos(*self.ponto_cursor)
        self.leitura.setVisible(True)

    def tecla_auxiliar(self, letra: str) -> bool:
        """M: o próximo ponto é o meio de dois cliques; A ou F: o próximo clique é o ponto de referência (a distância e
        o @dx;dy digitados contam dele). Só durante um comando que pede pontos."""
        if self.comando in (None, "apoio"):
            return False
        letra = letra.upper()
        if letra == "F" and self.mover_por_dois_pontos():     # 11/11/2026: no Mover flutuante, F pede os dois pontos
            return True
        if letra == "M":
            self.auxiliar, self.pontos_auxiliares = "medio", []
            self.cursorMudou.emit("Ponto médio: clique o primeiro ponto")
        elif letra in ("A", "F"):
            self.auxiliar, self.pontos_auxiliares = "referencia", []
            self.cursorMudou.emit("Referência: clique o ponto de referência")
        else:
            return False
        return True

    def _texto(self, texto: str) -> None:
        if texto != self.texto_cursor:
            self.texto_cursor = texto
            self.cursorMudou.emit(texto)

    def _uma_consulta_por_pixel(self):
        """IU.F115: o bloco do canvas da planta que consulta a cena uma vez por pixel (sem ele, um bloco vazio)."""
        import contextlib
        bloco = getattr(self.canvas, "uma_consulta_por_pixel", None)
        return bloco() if bloco is not None else contextlib.nullcontext()

    def clique(self, pos, aditivo: bool = False, ctrl: bool | None = None) -> None:
        """`aditivo`: Ctrl ou Shift somam à seleção. `ctrl`: só o Ctrl desfaz o deslocamento do título no grip e
        pula cadeado, grips e linhas de construção (revisão J.16: o Shift não tem esses efeitos)."""
        ctrl = aditivo if ctrl is None else ctrl
        if self.transparente is not None:              # 13/12/2026: o transparente consome os cliques dele
            self._clique_transparente(pos)
            return
        if self.comando is None and self._grip_pendente_vale():   # J.15n: segundo clique do grip
            ponto, _snap = self.resolver_ponto(pos)
            if self.auxiliar == "referencia":           # 19h38: F no grip, o clique é o ponto de referência
                self.auxiliar, self.referencia = None, ponto
                self.cursorMudou.emit("Grip: clique a posição final ou digite x;y (a partir da referência) ou a "
                                      "distância na direção do mouse. Esc cancela.")
                return
            self.concluir_grip_pendente(ponto)
            return
        if self.comando is None and self.pegar_grip(pos, restaurar=ctrl):
            return
        if self.comando is None and not ctrl and (cota := self.cadeado_em(pos)):
            self.cadeadoClicado.emit(cota)              # J.15g1: o clique no cadeado alterna paramétrica e comum
            return
        if self.comando is None and not ctrl and self.pegar_grip_corte(pos):
            return
        if self.comando is None and not ctrl and self.pegar_vertice(pos):
            return
        if self.comando is None and not ctrl and (linha := self.linha_em(pos)) is not None:
            self.elementoClicado.emit("", False)        # J.15n: a linha de construção escolhida mostra 3 grips
            self.linha_escolhida = linha
            self._mostrar_grip()
            return
        if self.comando is None:
            if self.linha_escolhida is not None:
                self.linha_escolhida = None
                self._mostrar_grip()
            # a seleção se resolve ao soltar: sem arrasto é o clique no elemento (ou no vazio, que limpa); com arrasto
            # é a caixa, mesmo começando em cima de uma laje (dentro do edifício tudo é laje)
            with self._uma_consulta_por_pixel():         # IU.F115: os itens do pixel vêm da cena uma vez
                ident = self.elemento_em(pos)
                # 13/12/2026 (TQS V26): fora do título, a face (ou a seção escrita) do vão escolhe só o trecho da viga
                self._trecho_no_clique = (self.trecho_do_clique(ident, pos)
                                          if ident and self._titulo_no_pixel(pos) is None else None)
            self._caixa = (QPointF(pos), aditivo, ident)
            return
        if self.comando == "enchimento":                # P.14: o clique escolhe (ou tira) a laje
            self.escolher_laje_do_enchimento(pos)
            return
        ponto, _snap = self.resolver_ponto(pos)
        self.ponto_cursor = ponto
        self.ponto_escolhido(ponto)

    def ponto_escolhido(self, ponto: tuple[float, float]) -> None:
        """Ponto do comando ativo (clique com snap ou valor digitado)."""
        if self.auxiliar == "referencia":               # A ou F: o clique só marca a referência
            self.referencia, self.auxiliar = tuple(ponto), None
            self._atualizar_marcador()
            return
        if self.auxiliar == "medio":                    # M: dois cliques, o ponto do comando é o meio
            if not self.pontos_auxiliares:
                self.pontos_auxiliares = [tuple(ponto)]
                self.cursorMudou.emit("Ponto médio: clique o segundo ponto")
                return
            a = self.pontos_auxiliares[0]
            self.auxiliar, self.pontos_auxiliares = None, []
            ponto = ((a[0] + ponto[0]) / 2, (a[1] + ponto[1]) / 2)
        self.referencia = None                          # a referência vale para um ponto só
        if self.comando == "origem":                    # J.19c: o ponto conhecido; o comando termina aqui
            self.ativar_selecionar()
            self.origemEscolhida.emit(float(ponto[0]), float(ponto[1]))
            return
        self.pontoClicado.emit(*ponto)
        if self.comando == "cubeta":                    # P.14: cada clique insere uma cubeta; Enter conclui
            self.cubetaPedida.emit(float(ponto[0]), float(ponto[1]))
            return
        if self.comando == "justapostas":               # P.14e: dois cliques dão a linha; o comando continua
            if self.base is None:
                self.base = tuple(ponto)
                self.cursorMudou.emit("Vigotas justapostas: clique o segundo ponto da linha (paralela às vigotas)")
                self._atualizar_marcador()
                return
            a, self.base = self.base, None
            self._atualizar_marcador()
            if math.dist(a, ponto) > 1e-6:
                self.justapostasPedidas.emit(float(a[0]), float(a[1]), float(ponto[0]), float(ponto[1]))
            return
        if self.comando == "apoio":
            encontro = self.encontro_em(ponto)
            if encontro is not None:
                self.encontroClicado.emit(encontro[0], encontro[1], encontro[2])
            return
        if self.comando == "corte":
            if self.base is None:
                self.base = ponto
            elif self.base2 is None:
                if math.dist(self.base, ponto) <= 1e-6:
                    self.base = None
                elif self.tipo_corte == "local":
                    a, self.base = self.base, None
                    tipo = self.tipo_corte
                    self.ativar_selecionar()            # 11/11/2026: comando concluído volta ao Selecionar
                    self.corteDesenhado.emit(a, ponto, tipo, 0.0)
                    return
                else:
                    self.base2 = ponto          # o terceiro ponto dá a profundidade e o lado da vista
            else:
                a, b = self.base, self.base2
                comp = math.dist(a, b)
                n = (-(b[1] - a[1]) / comp, (b[0] - a[0]) / comp)
                h = (ponto[0] - a[0]) * n[0] + (ponto[1] - a[1]) * n[1]
                if abs(h) > 1e-6:               # ponto sobre a linha: continua esperando a profundidade
                    self.base = self.base2 = None
                    if h < 0:                   # vista para o outro lado: inverte o sentido para a vista à esquerda
                        a, b, h = b, a, -h
                    tipo = self.tipo_corte
                    self.ativar_selecionar()            # 11/11/2026: comando concluído volta ao Selecionar
                    self.corteDesenhado.emit(a, b, tipo, h)
                    return
        elif self.comando == "pilar":
            self.elementoLancado.emit("Pilar", [ponto])
        elif self.comando == "sondagem":                # P.17f: cada clique lança um furo
            self.elementoLancado.emit("Sondagem", [ponto])
        elif self.comando in ("bordo", "abertura") and self.forma_lancamento() != "Poligonal":
            if self.base is None:                       # 10/11/2026: primeiro canto ou centro
                self.pontos_viga, self.base = [ponto], ponto
            else:
                forma = self._forma_ate(ponto)
                if forma is None:
                    return True                         # sem área: espera outro ponto
                pontos = list(forma.pontos) + ([forma.pontos[0]] if self.comando == "bordo" else [])
                self.pontos_viga, self.base = [], None
                self.elementoLancado.emit({"bordo": "Bordo", "abertura": "Abertura"}[self.comando], pontos)
                self.ativar_selecionar()                # 11/11/2026: concluído, volta ao Selecionar
                return
        elif self.comando in ("escada", "rampa", "pilar_inclinado") and self.fluxo_escada is not None:
            self.fluxo_escada("clique", ponto)          # K.10h e D-576: a janela principal conduz (troca de planta)
            return
        elif self.comando == "escada":                  # K.9b3: pé e topo da linha de subida; o segundo clique lança
            if not self.pontos_viga:
                self.pontos_viga, self.base = [ponto], ponto
            elif math.dist(self.pontos_viga[0], ponto) > 1e-6:
                pontos = [self.pontos_viga[0], ponto]
                self.pontos_viga, self.base = [], None
                self.elementoLancado.emit("Escada", pontos)
                self.ativar_selecionar()                # comando concluído volta ao Selecionar (regra de 11/11/2026)
                return
        elif self.comando in ("viga", "muro", "parede", "corte_piscina", "corrida", "cortina", "bordo", "abertura"):        # PLA-39: cada clique é um vértice; Enter ou direito conclui
            if not self.pontos_viga or math.dist(self.pontos_viga[-1], ponto) > 1e-6:
                self.pontos_viga.append(ponto)
            self.base = self.pontos_viga[-1]
            if self.comando == "corte_piscina" and len(self.pontos_viga) == 2:   # o corte: dois cliques e conclui
                self.concluir_viga()
                return
            if self.comando == "viga" and self.modo_viga == "cadeia" and len(self.pontos_viga) == 2:
                a, b = self.pontos_viga                 # P.16b: em cadeia, o trecho vira viga e o fim é o próximo início
                self.pontos_viga = [b]
                self.elementoLancado.emit("Viga", [a, b])
        elif self.comando == "laje":                    # J.2e (PLA-27): vazio, confirmação, título
            if self.fase_laje == "vazio" and self.modo_laje == "retangulo":   # P.16a: dois cantos opostos
                if self.pontos_viga and math.dist(self.pontos_viga[0], ponto) > 1e-6:
                    (x0, y0), (x1, y1) = self.pontos_viga[0], ponto
                    if abs(x1 - x0) > 1e-6 and abs(y1 - y0) > 1e-6:
                        self.pontos_viga = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
                        self.confirmar_vazio()          # o retângulo segue como o contorno desenhado
                elif not self.pontos_viga:
                    self.pontos_viga = [tuple(ponto)]
                    self.base = tuple(ponto)
            elif self.fase_laje == "vazio":
                vazio = None if self.pontos_viga or self.modo_laje == "contorno" else next(
                    (c for c in self.vazios if pg_ponto_no_poligono(ponto, c) == pg_DENTRO), None)
                # só dentro escolhe o vazio: o clique na borda (eixo da viga, snap no vértice) começa o contorno
                if vazio is not None:
                    self.vazio_escolhido = vazio
                elif self.vazio_escolhido is None and self.modo_laje != "ponto":   # J.3: fora de vazio, contorno
                    if not self.pontos_viga or math.dist(self.pontos_viga[-1], ponto) > 1e-6:
                        self.pontos_viga.append(ponto)
                    self.base = self.pontos_viga[-1]
            elif self.vazio_escolhido is not None and pg_ponto_no_poligono(ponto, self.vazio_escolhido) == pg_DENTRO:
                contorno = self.vazio_escolhido
                self.lajeLancada.emit(contorno, ponto)
                if not any(tuple(v) == tuple(contorno) for v in self.vazios):   # virou laje: volta ao Selecionar
                    self.ativar_selecionar()            # 11/11/2026 (antes seguia para o próximo vazio)
                    return
                # recusada (sem h, por exemplo): continua no título, com o mesmo vazio
        elif self.comando == "mover":                   # J.2d: ponto base e destino (flutuante: só o destino)
            if self.base is None:
                self.base = self.base_moveis = ponto
            else:
                a = self.base
                # IU.F87: o clique final só desloca os itens movidos (a planta inteira no próximo zoom ou arrasto)
                self._mover_adiado = (frozenset(self._ids_do_mover()), ponto[0] - a[0], ponto[1] - a[1])
                self.ativar_selecionar()
                self.moverPedido.emit(a, ponto)
                self._mover_adiado = None               # recusado ou sem diferença: nada a deslocar
                return
        elif self.comando == "estender":                # 10/11/2026: ponto base e destino, como o Mover
            if self.base is None:
                self.base = self.base_moveis = ponto
            else:
                a, caixa = self.base, self.caixa_cruzamento
                self.caixa_cruzamento = None            # repetir pede outra caixa (os vértices já saíram dela)
                self.ativar_selecionar()
                self.estenderPedido.emit(a, ponto, caixa)
                return
        elif self.comando == "linha":                   # linhas de construção encadeadas
            if self.base is not None and math.dist(self.base, ponto) > 1e-9:
                self.linhas_temporarias.append((tuple(self.base), tuple(ponto)))
                self.referencias = self._referencias_com_linhas()
                self.redesenhar_linhas()
            if self.base is None:
                self.cliques_forma = []                 # 10/11/2026: a cadeia guarda o início para o C fechar
            self.cliques_forma.append(tuple(ponto))
            self.base = tuple(ponto)
        elif self.comando == "cota_continua" and self.cadeia_cota is not None:
            # 11/11/2026: cada clique é a ponta da próxima cota, na mesma linha da anterior
            anterior, posicao, orientacao = self.cadeia_cota
            ponto = tuple(ponto)
            g = self.geometria_da_cota("Cota linear", [anterior, ponto, posicao], orientacao)
            if g is None:
                self.cursorMudou.emit("A cota contínua precisa de um ponto que avance na direção da cota")
            else:                                        # só avança se a cota foi criada (revisor J.12)
                antes = len(self._desenhos_do_pavimento())
                self.desenhoPedido.emit("Cota linear", orientacao, [anterior, ponto, posicao])
                if len(self._desenhos_do_pavimento()) > antes:
                    self.cadeia_cota = (ponto, posicao, orientacao)
                    self.base = ponto
        elif self.comando in COMANDOS_ANOTACAO:         # J.3h: texto e símbolos gravados
            tipo, estilo, cliques = COMANDOS_ANOTACAO[self.comando]
            self.cliques_forma.append(tuple(ponto))
            self.base = tuple(ponto)
            if self.comando == "cota_continua" and len(self.cliques_forma) >= cliques:
                pontos, self.cliques_forma = list(self.cliques_forma), []
                from estructo.desenho.cotas import orientacao_linear
                orientacao = orientacao_linear(*pontos)
                if self.geometria_da_cota("Cota linear", pontos, orientacao) is None:
                    self.cursorMudou.emit("A cota precisa de dois pontos diferentes na direção medida")
                    self.base = None
                else:
                    antes = len(self._desenhos_do_pavimento())
                    self.cadeia_cota_id = ""            # primeiro elo: cadeia nova
                    self.desenhoPedido.emit("Cota linear", orientacao, pontos)
                    if len(self._desenhos_do_pavimento()) > antes:
                        self.cadeia_cota = (pontos[1], pontos[2], orientacao)
                        self.base = pontos[1]
                    else:
                        self.base = None
            elif len(self.cliques_forma) >= cliques:
                pontos, self.cliques_forma, self.base = list(self.cliques_forma), [], None
                if self.comando == "hachura_retangulo":
                    (x0, y0), (x1, y1) = pontos
                    if abs(x1 - x0) <= 1e-9 or abs(y1 - y0) <= 1e-9:
                        self.cursorMudou.emit("Hachura: o retângulo precisa de largura e altura")
                    else:
                        self.desenhoPedido.emit(tipo, estilo, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
                elif cliques == 2 and math.dist(*pontos) <= 1e-9:
                    self.cursorMudou.emit("São precisos dois pontos diferentes")
                else:
                    self.desenhoPedido.emit(tipo, estilo, pontos)   # criado, a janela volta ao Selecionar
        elif self.comando == "polilinha":               # J.3g: como a Linha; clicar no primeiro vértice fecha
            if self.base is not None and math.dist(self.base, ponto) > 1e-9:
                self.linhas_temporarias.append((tuple(self.base), tuple(ponto)))
                self.referencias = self._referencias_com_linhas()
                self.redesenhar_linhas()
            if self.cliques_forma and len(self.cliques_forma) > 2 and math.dist(self.cliques_forma[0], ponto) < 1e-9:
                self.cliques_forma, self.base = [], None   # fechou: a próxima polilinha começa no próximo clique
            else:
                self.cliques_forma.append(tuple(ponto))
                self.base = tuple(ponto)
        elif self.comando in fm.CLIQUES:                # J.3g: retângulo, polígono, círculo, arco, elipse
            self.cliques_forma.append(tuple(ponto))
            self.base = tuple(ponto)
            if len(self.cliques_forma) >= fm.CLIQUES[self.comando]:
                forma = fm.forma_dos_cliques(self.comando, self.cliques_forma, self.lados_poligono)
                self.cliques_forma, self.base = [], None
                if forma is not None:
                    self.adicionar_forma_temporaria(forma)
                    self.ativar_selecionar()            # 11/11/2026: concluído, volta ao Selecionar
                    return
                else:                                   # revisor m2: forma sem tamanho (ou arco alinhado)
                    self.cursorMudou.emit("Forma sem tamanho (ou pontos alinhados no arco): não foi desenhada")
            elif self.comando in ("circulo", "poligono"):
                self.base = self.cliques_forma[0]       # a distância digitada é o raio, a partir do centro
        elif self.comando == "espelhar":                # eixo de simetria por dois pontos
            if self.base is None:
                self.base = tuple(ponto)
            elif math.dist(self.base, ponto) > 1e-9:
                a = self.base
                self.ativar_selecionar()
                self.espelharPedido.emit(a, tuple(ponto))
                return
        elif self.comando == "rodar":                   # J.4: centro, direção de referência e direção final
            if self.base is None:
                self.base = tuple(ponto)
            elif self.base2 is None:
                if math.dist(self.base, ponto) > 1e-9:
                    self.base2 = tuple(ponto)
            elif math.dist(self.base, ponto) > 1e-9:
                angulo = self.angulo_do_rodar(self.base, self.base2, tuple(ponto))
                centro = self.base
                self.ativar_selecionar()
                self.rodarPedido.emit(centro, angulo)
                return
        elif self.comando == "escalar":                 # J.13: ponto base, comprimento de referência e o novo
            if self.base is None:
                self.base = tuple(ponto)
            elif self.base2 is None:
                if math.dist(self.base, ponto) > 1e-9:
                    self.base2 = tuple(ponto)
            elif math.dist(self.base, ponto) > 1e-9:
                self._concluir_escalar(math.dist(self.base, ponto) / math.dist(self.base, self.base2))
                return
        elif self.comando == "copiar":                  # PLA-41: só o ponto base
            self.ativar_selecionar()
            self.copiaBase.emit(ponto)
            return
        elif self.comando == "colar":                   # PLA-41: onde fica o ponto base da cópia
            self.ativar_selecionar()
            self.colarPedido.emit(ponto)
            return
        elif self.comando == "medir":
            if self.base is None:
                self.base = ponto
                self.medida = None
            else:
                medida = math.dist(self.base, ponto)
                self.ativar_selecionar()                # 11/11/2026: concluído, volta ao Selecionar
                self.medida = medida                    # a medida fica na barra de estado
                self.medidaFeita.emit(medida)
                self._atualizar_marcador()
                return
        self._atualizar_marcador()

    def digitar(self, texto: str) -> bool:
        """Entrada digitada (comprimentos na unidade da tela, ângulo em graus). Devolve se virou ponto."""
        grip = self._grip_pendente if self.comando is None and self._grip_pendente_vale() else None
        if (grip is not None and grip[1] == 2 and self._texto_do_grip(grip[0]) is not None
                and texto.strip().lower().endswith("x")):
            texto = texto.strip()[:-1]                  # J.15m: "2x" só no grip de escala do texto = multiplicador 2
        entrada = sn.ler_entrada(texto)
        self.entrada.clear()
        self.canvas.setFocus()
        if entrada is not None and grip is not None:
            return self._digitar_no_grip(entrada)
        if entrada is None or self.comando is None:
            return False
        unidade = un.unidade_de_apresentacao("coordenada")       # 10/11/2026: cm por padrão
        tipo, valor = entrada
        m = lambda v: un.para_interna(v, "coordenada", unidade)   # noqa: E731
        if self.comando == "escalar" and self.base is not None and tipo == "distancia":
            # J.13: depois do ponto base, o número é o fator; depois da referência, o novo comprimento (na unidade da
            # tela), e o fator é novo / referência (como o Scale › Reference dos CADs)
            fator = valor if self.base2 is None else m(valor) / math.dist(self.base, self.base2)
            from estructo.modelo.comandos import FATOR_ESCALA_MINIMO
            if fator >= FATOR_ESCALA_MINIMO and abs(fator - 1.0) > 1e-12:
                self._concluir_escalar(fator)
                return True
            self.cursorMudou.emit("Escalar: o fator deve ser positivo (pelo menos 0,001) e diferente de 1")
            return False
        entrada = self.entrada_em_metros(entrada)
        if (self.comando == "elipse" and len(self.cliques_forma) == 2 and tipo == "distancia"
                and self.referencia is None and entrada[1] > 0):
            # J.3g (revisor m1): na elipse, a distância digitada depois do eixo é o outro semi-eixo
            (cx, cy), (ex, ey) = self.cliques_forma
            a = math.hypot(ex - cx, ey - cy)
            if a <= 1e-9:                                   # dois cliques no mesmo ponto: não há eixo
                self.cursorMudou.emit("Elipse: o fim do eixo está sobre o centro; U tira o último ponto")
                return False
            ponto = (cx - (ey - cy) / a * entrada[1], cy + (ex - cx) / a * entrada[1])
            self.ponto_cursor, self.ultimo_snap = ponto, None
            self.ponto_escolhido(ponto)
            return True
        try:
            base = self.ponto_de_referencia()
            ponto = self.ponto_da_entrada(entrada, base, self.ponto_cursor)
        except ValueError:
            return False
        self.ponto_cursor, self.ultimo_snap = ponto, None
        self.ponto_escolhido(ponto)
        return True

    def ponto_do_texto(self, texto: str):
        """Ponto (m) de uma coordenada digitada (x;y, @dx;dy, #x;y, r<ângulo) com a referência atual; distância e texto
        incompleto → None. É o mesmo cálculo do Enter (`digitar`)."""
        entrada = sn.ler_entrada(texto)
        if entrada is None or entrada[0] == "distancia":
            return None
        entrada = self.entrada_em_metros(entrada)
        try:
            base = self.ponto_de_referencia()
            return self.ponto_da_entrada(entrada, base, self.ponto_cursor)
        except ValueError:
            return None

    def _previa_digitada(self, texto: str) -> None:
        """Pedido de 11/11/2026 18h36: no lançamento (pilar, viga, laje...) e nos comandos de ponto, enquanto a
        coordenada digitada se lê, o elemento solto no mouse (a prévia) vai para ela; o Enter confirma. Texto apagado
        ou incompleto: a prévia volta ao cursor no próximo movimento do mouse."""
        ponto = self.ponto_do_texto(texto) if self.comando is not None and texto else None
        self._ponto_digitado = ponto
        if ponto is not None:
            self.ponto_cursor, self.ultimo_snap = ponto, None
            self._atualizar_marcador()

    def _mostrar_eco_entrada(self, texto: str | None = None) -> None:
        """20/12/2026 (Eng. Rodrigo): o texto digitado aparece num quadro junto ao ponto da prévia (ou ao ponteiro),
        mesmo com a entrada da barra escondida no «»; sem texto, o quadro some."""
        texto = self.entrada.text() if texto is None else texto
        if not texto:
            self.eco_entrada.setVisible(False)
            return
        self.eco_entrada.setText(texto)
        self.eco_entrada.adjustSize()
        self._posicionar_eco_entrada()
        self.eco_entrada.setVisible(True)
        self.eco_entrada.raise_()

    def _posicionar_eco_entrada(self) -> None:
        area = self.canvas.viewport().rect()
        if self.ponto_cursor is not None:
            p = self.canvas.mapFromScene(QPointF(*self.ponto_cursor))
            x, y = p.x() + 18, p.y() + 18
        else:
            x, y = 12, area.height() - self.eco_entrada.height() - 12
        x = max(0, min(x, area.width() - self.eco_entrada.width()))
        y = max(0, min(y, area.height() - self.eco_entrada.height()))
        self.eco_entrada.move(x, y)

    def _digitar_no_grip(self, entrada) -> bool:
        """J.15m/J.15n: com um grip escolhido no clique-clique, o número no grip de escala do texto é o multiplicador;
        o resto é o ponto (x;y relativo ao grip, #x;y absoluto, @dx;dy, distância na direção do cursor)."""
        ident, k, vertices = self._grip_pendente
        tipo, valor = entrada
        if self._texto_do_grip(ident) is not None and k == 2 and tipo == "distancia":
            self._grip_pendente = None
            self.previa.setPath(QPainterPath())
            self.textoMultiplicado.emit(ident, float(valor))
            return True
        entrada = self.entrada_em_metros(entrada)
        try:
            base = tuple(self.referencia) if self.referencia is not None else tuple(vertices[k])
            ponto = self.ponto_da_entrada(entrada, base, self.ponto_cursor)
        except ValueError:
            return False
        self.concluir_grip_pendente(ponto)
        return True

    def definir_tipo_corte(self, tipo: str) -> None:
        """Tipo dos próximos cortes; escolher no menu já liga o comando."""
        self.tipo_corte = tipo
        self.acoes_corte[tipo].setChecked(True)
        if not self.botao_corte.isChecked():
            self.botao_corte.setChecked(True)

    def _definir_corte(self, ligado: bool) -> None:
        if ligado and self.botao_medir.isChecked():
            self.botao_medir.blockSignals(True)
            self.botao_medir.setChecked(False)
            self.botao_medir.blockSignals(False)
        self.comando = "corte" if ligado else (None if self.comando == "corte" else self.comando)
        self.base = self.base2 = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()

    def _definir_medir(self, ligado: bool) -> None:
        if ligado and self.botao_corte.isChecked():
            self.botao_corte.blockSignals(True)
            self.botao_corte.setChecked(False)
            self.botao_corte.blockSignals(False)
        self.comando = "medir" if ligado else (None if self.comando == "medir" else self.comando)
        self.base = None
        self.medida = None
        self._atualizar_selecionar()
        self._atualizar_marcador()

    def cancelar(self, limpar_selecao: bool = True) -> None:
        """Esc (Eng. Rodrigo, 21/11/2026): um único Esc encerra tudo o que estiver em andamento (ponto base, grip,
        caixa de seleção, M/A/F, comando ou lançamento) e volta ao Selecionar. Já no Selecionar, sem nada pendente,
        limpa a seleção (como no Revit)."""
        if self.alvo_erro is not None:                   # a linha elástica do erro sai no primeiro Esc
            self.largar_erro()
            return
        if self.transparente is not None:                # 13/12/2026: Esc no transparente volta ao comando
            self._fim_do_transparente()
            return
        havia_pendente = (self._grip_pendente is not None or self.linha_escolhida is not None
                          or self._caixa is not None or self.auxiliar is not None or self.referencia is not None
                          or self.comando is not None or self.lancamento is not None)
        self._ponto_digitado = None                     # revisão J.16: a prévia volta ao cursor
        self._arrastando_selecao = False
        if self._grip_pendente is not None:            # J.15n: Esc larga o grip escolhido
            self._grip_pendente = None
            self.previa.setPath(QPainterPath())
        self.linha_escolhida = None
        if self._caixa is not None:
            self._caixa = None
            self.caixa_selecao.setVisible(False)
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None
        if self.comando is not None or self.lancamento is not None:
            self.ativar_selecionar()                    # o Mover flutuante devolve a seleção ao lugar
        else:
            self._mostrar_grip()
        if not havia_pendente and self.selecao and limpar_selecao:
            self.elementoClicado.emit("", False)
        if self.comando is None and limpar_selecao:
            self.escNoSelecionar.emit()                 # a janela encerra o que espera seleção (viga entre pilares)
        self._atualizar_marcador()

    def ativar_selecionar(self) -> None:
        """Botão Selecionar (e Esc): sai do comando ativo."""
        self.fluxo_escada = None                        # K.10h: o lançamento da escada em curso acaba
        self.largar_grip_pendente()
        self._ponto_digitado = None                     # revisão J.16: a coordenada digitada não sobra
        if self.entrada.text():
            self.entrada.clear()
        self.auxiliar, self.pontos_auxiliares, self.referencia = None, [], None
        self.mover_flutuante = False
        self.cadeia_cota = None
        if self.comando not in (None,) + COMANDOS_DESENHO:   # outro comando terminou: as linhas de construção somem
            self.limpar_linhas_temporarias()
        self.cliques_forma = []
        for botao in (self.botao_medir, self.botao_corte):
            if botao.isChecked():
                botao.setChecked(False)
        lancando = self.lancamento is not None
        self.acao_forma.setVisible(False)
        self.comando = None
        self.lancamento = None
        self.pontos_viga = []
        self.moveis, self.base_moveis = [], None
        self._largar_copia_mover()                      # IU.F87
        self.vazio_escolhido, self.fase_laje = None, "vazio"
        self.base = self.base2 = None
        self._atualizar_selecionar()
        self._atualizar_marcador()
        if lancando:
            self.lancamentoEncerrado.emit()
