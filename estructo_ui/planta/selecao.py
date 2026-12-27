"""Seleção, menu do botão direito, grips e marcadores da consistência (`VistaPlanta`).

Métodos da `VistaPlanta` (item 10b da revisão de otimização, 27/11/2026), copiados sem mudança de
`planta/vista.py`; a vista herda deste mixin, e `self` é sempre a `VistaPlanta`.
"""
from __future__ import annotations

import math
from PySide6.QtCore import QPointF
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush
from PySide6.QtGui import QColor
from PySide6.QtGui import QCursor
from PySide6.QtGui import QFont
from PySide6.QtGui import QPainterPath
from PySide6.QtGui import QPen
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import QGraphicsEllipseItem
from PySide6.QtWidgets import QGraphicsItem
from PySide6.QtWidgets import QGraphicsRectItem
from PySide6.QtWidgets import QGraphicsSimpleTextItem
from estructo import planta as pl
from estructo.geometria.coordenadas import Referencial
from estructo.geometria.solidos import contorno_do_pilar
from estructo.modelo.elementos import DESENHOS_COM_GRIP
from estructo_ui.desenho2d import grips as gr
from estructo_ui.tema import CORES
from estructo_ui.planta.comum import (COMANDOS_QUE_CONCLUEM, GRIP_PX, MARCADOR_CONSISTENCIA_PX, RAIO_CANTO_PX, RAIO_CLIQUE_PX,
    TIPOS_COM_GRIP, Z_MARCADOR, _ident_do_item, _pai_do_item)


def _e_corpo_de_laje(item) -> bool:
    """O preenchimento da laje (o item da figura, fora do título). Pedido do Eng. Rodrigo (13/12/2026, rodada no TQS
    V26 de 12/12): como no Modelador do TQS, a laje só se pré-seleciona e se escolhe pelo título; o miolo não brilha
    nem escolhe (a caixa de seleção continua pegando a laje)."""
    return item.data(1) == "ativo" and item.data(2) == "Laje" and not item.data(4)


class SelecaoGripsMixin:
    # --- seleção ---------------------------------------------------------------------------------
    conjunto = None              # MET.26: `ConjuntoMarcado`, posto pela janela; a seleção que é ele sai em vermelho
    em_conjunto = False

    def cor_da_selecao(self) -> str:
        return CORES.vermelho if self.em_conjunto else CORES.selecao_vista

    def selecionar(self, ids) -> frozenset[str]:
        if frozenset(ids) != self.selecao:
            self.largar_grip_pendente()                 # outra seleção (árvore, 3D, painel): o grip pendente cai
        antes, era = self.selecao, self.em_conjunto
        self.selecao = frozenset(ids)
        self.em_conjunto = self.conjunto is not None and self.conjunto.e_a_selecao(self.selecao)
        if self.trecho_escolhido is not None and self.selecao != {self.trecho_escolhido[0]}:
            self.trecho_escolhido = None                # outra seleção: o trecho escolhido pela face cai
        # I11: só o que entrou ou saiu da seleção; o conjunto troca a cor também do que já estava nela
        self._estilo_selecao(somente=antes ^ self.selecao if self.em_conjunto == era else antes | self.selecao)
        self._mostrar_grip()
        return self.selecao

    # --- trecho de viga (13/12/2026, TQS V26: título = viga inteira; face ou seção do vão = só o trecho) -------------
    def _viga_ativa(self, ident: str):
        pav = self._pavimento_ativo_obj() if ident and self.edificio is not None else None
        return next((v for v in pav.vigas if v.id == ident), None) if pav is not None else None

    def trecho_do_clique(self, ident: str, pos) -> int | None:
        """Índice do vão (entre apoios, `trechos_viga.vaos_da_viga`) que o clique em `pos` (fora do título) escolhe na
        viga `ident`; None se não é viga ou se a viga tem um vão só (aí o vão é a viga inteira)."""
        from estructo.modelo import trechos_viga as tv
        v = self._viga_ativa(ident)
        vaos = self._vaos_da_viga(v) if v is not None else []
        if len(vaos) < 2:
            return None
        return tv.vao_no_ponto(self.edificio, v, self._modelo_no_pixel(float(pos.x()), float(pos.y())), vaos)

    def _vaos_da_viga(self, viga) -> list:
        """Os vãos da viga guardados enquanto o desenho é o mesmo (a planta refaz `figuras` a cada comando): o cursor
        pede a cada movimento."""
        from estructo.modelo import trechos_viga as tv
        guardado = getattr(self, "_guarda_vaos", None)
        if guardado is None or guardado[0] is not self.figuras:
            guardado = self._guarda_vaos = (self.figuras, {})
        chave = (viga.id, tuple(tuple(p) for p in viga.pontos))
        if chave not in guardado[1]:
            guardado[1][chave] = tv.vaos_da_viga(self.edificio, viga)
        return guardado[1][chave]

    def poligono_do_trecho(self, ident: str, indice: int):
        """Faixa (m) do vão `indice` da viga, com a largura e a excentricidade dele; None se não existe."""
        from estructo.geometria.solidos import faixa_viga
        from estructo.modelo import trechos_viga as tv
        v = self._viga_ativa(ident)
        vaos = self._vaos_da_viga(v) if v is not None else []
        if not 0 <= indice < len(vaos):
            return None
        a, b = tv.extremos_do_vao(self.edificio, v, indice, vaos)      # IU.F115: os vãos guardados da planta (o
        s = tv.secao_do_vao(self.edificio, v, indice, vaos)            # clique refazia os apoios duas vezes)
        return list(faixa_viga(a, b, s["b"], v.alinhamento, s["exc"]))

    def _mostrar_trecho(self) -> None:
        """O trecho escolhido pela face fica realçado (preenchido na cor da seleção) sobre a viga selecionada."""
        t = self.trecho_escolhido
        poligono = self.poligono_do_trecho(*t) if t is not None and t[0] in self.selecao else None
        if not poligono:
            self.realce_trecho.setVisible(False)
            return
        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF([QPointF(*p) for p in poligono]))
        caminho.closeSubpath()
        cor = QColor(CORES.selecao_vista).lighter(150)  # mais claro que a viga selecionada: o trecho se destaca
        caneta = QPen(cor, 2.5)
        caneta.setCosmetic(True)
        fundo = QColor(cor)
        fundo.setAlpha(200)
        self.realce_trecho.setPen(caneta)
        self.realce_trecho.setBrush(QBrush(fundo))
        self.realce_trecho.setPath(self.sem_pilares(caminho))
        self.realce_trecho.setVisible(True)

    # --- menu do botão direito (J.1k, PLA-38) ------------------------------------------------------
    def botao_direito(self, pos, global_pos=None) -> bool:
        """Botão direito: no comando, fica para a confirmação (J.2e); sem comando, sobre um elemento fora da seleção
        seleciona só ele, e com seleção pede o menu (Propriedades, Mover, Copiar, Apagar, propriedades, Ponto fixo)."""
        if self.comando in ("escada", "rampa", "pilar_inclinado") and self.fluxo_escada is not None:
            self.fluxo_escada("direito", None)          # K.10h e D-576: troca para a planta de chegada
            return True
        if self.comando in COMANDOS_QUE_CONCLUEM:
            self.concluir_e_selecionar()                # PLA-39: conclui; desde 11/11/2026 volta ao Selecionar
            return True
        if self.comando == "laje":
            self.confirmar_vazio()                      # PLA-27: o botão direito confirma o vazio
            return True
        if self.comando is not None:
            return False
        if self.confirma_selecao:
            self.repetirPedido.emit()                   # Q.2b4: a janela espera seleção (bloco, viga entre pilares)
            return True
        ident = self.elemento_em(pos)
        if ident and ident not in self.selecao:
            self.elementoClicado.emit(ident, False)
        if not self.selecao:
            self.repetirPedido.emit()                   # PLA-50: fora de elemento e sem seleção, repete o último
            return True
        canto = ""
        figura = next((f for f in self.figuras if f.elemento_id == ident and f.camada == "ativo"), None)
        if figura is not None:
            raio = RAIO_CANTO_PX / max(self._escala, 1e-9)
            canto = pl.canto_no_ponto(figura, self._modelo_no_pixel(float(pos.x()), float(pos.y())), raio)
        if global_pos is None:
            global_pos = self.canvas.viewport().mapToGlobal(QPointF(pos).toPoint())
        self.menuPedido.emit(global_pos, ident, canto)
        return True

    # --- grip do título (pedido de 09/11/2026) ------------------------------------------------------
    def elemento_do_grip(self) -> str | None:
        """Elemento cujo título tem grip (PLA-37: pilar, viga ou laje; fundação quando existir): o único selecionado
        no pavimento ativo."""
        if len(self.selecao) == 1 and next(iter(self.selecao)) in getattr(self, "marcas_nivel_itens", {}):
            return next(iter(self.selecao))           # marca de nível da laje (10/11/2026): grip próprio
        ids = [f.elemento_id for f in self.figuras if f.camada == "ativo" and f.tipo in TIPOS_COM_GRIP
               and f.elemento_id in self.selecao]
        return ids[0] if len(self.selecao) == 1 and len(ids) == 1 and ids[0] in self.rotulos else None

    viga_do_grip = elemento_do_grip           # nome do J.1g, mantido

    def ids_dos_cortes(self) -> set[str]:
        """IDs dos cortes desenhados nesta planta (do pavimento ativo e do edifício)."""
        if self.edificio is None:
            return set()
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return {c.id for c in (*(pav.cortes if pav else ()), *self.edificio.cortes)}

    LISTAS_DE_CARGAS = ("cargas_pontuais", "impactos_pilar", "cargas_reservatorio", "cargas_cobertura", "cargas_empuxo")

    def ids_das_cargas(self) -> set[str]:
        """IDs das cargas da planta ativa que se escolhem (as soltas e as de dentro da laje e da viga)."""
        if self.edificio is None or not self._cargas_visiveis():
            return set()
        pav = self._pavimento_ativo_obj()
        if pav is None:
            return set()
        from estructo.modelo import cargas_internas as ci
        return {c.id for nome in self.LISTAS_DE_CARGAS for c in getattr(pav, nome, ())} | set(ci.ids_do_pavimento(pav))

    def elementos_escolhidos(self) -> frozenset[str]:
        """A seleção sem os cortes (J.1h): o que Mover e Copiar levam."""
        return self.selecao - self.ids_dos_cortes()

    def corte_do_grip(self):
        """J.1h: o corte da planta (do pavimento ativo ou do edifício) quando é o único escolhido; senão None."""
        if len(self.selecao) != 1 or self.edificio is None:
            return None
        ident = next(iter(self.selecao))
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        cortes = list(pav.cortes if pav else ()) + list(self.edificio.cortes)
        return next((c for c in cortes if c.id == ident), None)

    @staticmethod
    def pontos_dos_grips(corte) -> dict[str, tuple[float, float]]:
        """Grips do corte: as duas pontas e, com caixa de escopo, o meio do lado de trás (profundidade)."""
        a, b = tuple(corte.a), tuple(corte.b)
        saida = {"a": a, "b": b}
        c = math.dist(a, b)
        if corte.tipo != "local" and corte.profundidade > 0 and c > 1e-9:
            n = (-(b[1] - a[1]) / c, (b[0] - a[0]) / c)
            h = corte.profundidade
            saida["profundidade"] = ((a[0] + b[0]) / 2 + n[0] * h, (a[1] + b[1]) / 2 + n[1] * h)
        return saida

    def _mostrar_grips_corte(self) -> None:
        for g in self.grips_corte:
            if g.scene() is not None:
                self.cena.removeItem(g)
        self.grips_corte = []
        corte = self.corte_do_grip()
        if corte is None:
            return
        caneta = QPen(QColor(CORES.selecao_vista), 1.2)
        caneta.setCosmetic(True)
        for nome, (x, y) in self.pontos_dos_grips(corte).items():
            g = QGraphicsRectItem(-GRIP_PX / 2, -GRIP_PX / 2, GRIP_PX, GRIP_PX)
            g.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            g.setZValue(Z_MARCADOR)
            g.setData(1, "grip")
            g.setData(2, nome)
            g.setPen(caneta)
            g.setBrush(QColor(CORES.selecao_vista).lighter(160))
            g.setPos(x, y)
            self.cena.addItem(g)
            self.grips_corte.append(g)

    def pegar_grip_corte(self, pos) -> bool:
        """Clique num grip do corte escolhido: começa a arrastar a ponta (com os snaps) ou a profundidade."""
        corte = self.corte_do_grip()
        if corte is None:
            return False
        folga = GRIP_PX / 2 + 2
        for g in self.grips_corte:
            p = self.canvas.mapFromScene(g.pos())
            if abs(pos.x() - p.x()) <= folga and abs(pos.y() - p.y()) <= folga:
                self._arrasto_corte = (corte, g.data(2))
                return True
        return False

    def geometria_do_arrasto(self, ponto) -> tuple:
        """(a, b, profundidade) do corte com o grip arrastado até o ponto do modelo. A profundidade é a distância ao
        alinhamento; do outro lado, as pontas trocam (a vista vira, como no desenho do corte)."""
        corte, alca = self._arrasto_corte
        a, b, h = tuple(corte.a), tuple(corte.b), float(corte.profundidade)
        if alca in ("a", "b"):
            # pedido de 23/11/2026 10h15–10h16: com o ortogonal ligado, a ponta só anda na direção ortogonal; o corte
            # criado na horizontal ou na vertical continua alinhado ao ser esticado ou encurtado (só a coordenada ao
            # longo do alinhamento segue o cursor e o snap); inclinado, a ponta trava em 0° ou 90° a partir da outra.
            # Com o ortogonal desligado, a alça é livre.
            x, y = float(ponto[0]), float(ponto[1])
            if "Ortogonal" in self.snaps_ligados:
                fixa = b if alca == "a" else a
                if abs(a[1] - b[1]) < 1e-9:
                    y = a[1]
                elif abs(a[0] - b[0]) < 1e-9:
                    x = a[0]
                elif abs(x - fixa[0]) >= abs(y - fixa[1]):
                    y = fixa[1]
                else:
                    x = fixa[0]
            if alca == "a":
                a = (x, y)
            else:
                b = (x, y)
        else:
            c = math.dist(a, b)
            n = (-(b[1] - a[1]) / c, (b[0] - a[0]) / c)
            h = (ponto[0] - a[0]) * n[0] + (ponto[1] - a[1]) * n[1]
            if h < 0:
                a, b, h = b, a, -h
        return a, b, h

    def arrastar_grip_corte(self, pos) -> None:
        ponto, _snap = self.resolver_ponto(pos)
        self.ponto_cursor = ponto
        a, b, h = self.geometria_do_arrasto(ponto)
        caminho = QPainterPath()
        caminho.moveTo(*a)
        caminho.lineTo(*b)
        c = math.dist(a, b)
        if h > 0 and c > 1e-9:
            n = (-(b[1] - a[1]) / c * h, (b[0] - a[0]) / c * h)
            caminho.lineTo(b[0] + n[0], b[1] + n[1])
            caminho.lineTo(a[0] + n[0], a[1] + n[1])
            caminho.closeSubpath()
        self.previa.setPath(caminho)
        self.previa.setVisible(True)

    def soltar_grip_corte(self, pos) -> None:
        """Fim do arrasto do grip: pontas e profundidade novas vão para a janela (ação que o Ctrl+Z desfaz)."""
        if self._arrasto_corte is None:
            return
        ponto, _snap = self.resolver_ponto(pos)
        corte = self._arrasto_corte[0]
        a, b, h = self.geometria_do_arrasto(ponto)
        self._arrasto_corte = None
        self.previa.setPath(QPainterPath())
        if math.dist(a, b) < 1e-6:                      # pontas iguais: não há corte
            return
        if corte.tipo != "local" and corte.profundidade > 0 and h < 0.01:   # a caixa de escopo não some no arrasto
            return
        if (a, b, h) == (tuple(corte.a), tuple(corte.b), corte.profundidade):
            return
        self.corteEditado.emit(corte.id, a, b, float(h))

    # --- grip no vértice (pedido de 09/11/2026 22h18) ---------------------------------------------------
    def caixa_do_texto(self, d) -> list[tuple[float, float]] | None:
        """J.15m: cantos do texto como desenhado (inserção, inferior direito, superior direito, superior esquerdo), em
        m. A largura e a altura vêm do item da tela (dependem da fonte), medidas na direção do ângulo do texto."""
        itens = self.itens_desenho.get(d.id) or []
        item = next((i for i in itens if isinstance(i, QGraphicsSimpleTextItem)), None)
        if item is None or not d.pontos:
            return None
        ix, iy = map(float, d.pontos[0])
        u = (math.cos(d.angulo), math.sin(d.angulo))
        v = (-u[1], u[0])
        r = item.boundingRect()
        cantos = [item.mapToScene(q) for q in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight())]
        w = max((c.x() - ix) * u[0] + (c.y() - iy) * u[1] for c in cantos)
        h = max((c.x() - ix) * v[0] + (c.y() - iy) * v[1] for c in cantos)
        return [(ix, iy), (ix + u[0] * w, iy + u[1] * w), (ix + u[0] * w + v[0] * h, iy + u[1] * w + v[1] * h),
                (ix + v[0] * h, iy + v[1] * h)]

    def cantos_do_texto_do_furo(self, furo) -> list[tuple[float, float]] | None:
        """Pedido de 11/11/2026 18h27: [inserção (alto à esquerda da primeira linha), fim da primeira linha na direção
        do texto] em m, ou None sem texto na tela. O fim fica na largura da linha mais comprida."""
        textos = [i for i in self.itens_desenho.get(furo.id) or () if isinstance(i, QGraphicsSimpleTextItem)]
        if not textos:
            return None
        ins = textos[0].mapToScene(textos[0].boundingRect().topLeft())
        u = (math.cos(furo.angulo_texto), math.sin(furo.angulo_texto))
        largura = max(max((c.x() - ins.x()) * u[0] + (c.y() - ins.y()) * u[1]
                          for c in (t.mapToScene(t.boundingRect().topRight()),
                                    t.mapToScene(t.boundingRect().bottomRight()))) for t in textos)
        return [(ins.x(), ins.y()), (ins.x() + u[0] * largura, ins.y() + u[1] * largura)]

    def _hachura_do_grip(self, ident: str):
        return next((d for p in self.edificio.pavimentos for d in getattr(p, "desenhos", ())
                     if d.id == ident and d.tipo == "Hachura"), None) if self.edificio is not None else None

    def _furo_do_grip(self, ident: str):
        return next((f for p in self.edificio.pavimentos for f in getattr(p, "furos_viga", ())
                     if f.id == ident), None) if self.edificio is not None else None

    def vertices_do_grip(self) -> tuple[str, list[tuple[float, float]]] | None:
        """(ID, vértices em m) do pilar ou da viga quando é o único escolhido no pavimento ativo: os cantos da seção
        do pilar nesta planta (o retângulo ou o polígono) ou os pontos do eixo da viga; senão None."""
        if self.linha_escolhida is not None and not self.selecao:   # J.15n: pontas e meio da linha de construção
            if 0 <= self.linha_escolhida < len(self.linhas_temporarias):
                a, b = self.linhas_temporarias[self.linha_escolhida]
                return f"linha:{self.linha_escolhida}", [tuple(a), tuple(b), ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)]
            self.linha_escolhida = None
        if len(self.selecao) != 1 or self.edificio is None:
            return None
        ident = next(iter(self.selecao))
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        if pav is None:
            return None
        viga = next((v for v in pav.vigas if v.id == ident), None)
        if viga is not None:
            return ident, [tuple(p) for p in viga.pontos]
        cota = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo.startswith("Cota ")), None)
        if cota is not None:                             # J.15g2: pontos medidos (onde estão agora) e a posição
            from estructo.desenho import cotas as ct
            mapa = self.mapa_de_ancoras() if any(cota.ancoras) else {}
            return ident, [tuple(p) for p in ct.pontos_da_cota(cota, mapa)[0]]
        texto = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo == "Texto"), None)
        if texto is not None:                            # J.15m: inserção, giro (inferior direito) e escala
            caixa = self.caixa_do_texto(texto)
            return (ident, caixa[:3]) if caixa is not None else None
        nivel = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo == "Nível"
                      and d.estilo == "planta" and d.pontos), None)
        if nivel is not None:                            # pedido de 11/11/2026 09h16: símbolo e texto (chamada)
            return ident, [tuple(nivel.pontos[0]), self.ponto_do_texto_do_nivel(nivel)]
        hachura = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo == "Hachura"), None)
        if hachura is not None and not self.modo_plotagem:
            return None                                  # 21h04: a hachura só se edita no modo de plotagem
        if hachura is not None:                          # 22/11/2026 21h01: vértices e, depois, o meio de cada lado
            pts = [tuple(q) for q in hachura.pontos]
            meios = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(pts, pts[1:] + pts[:1])]
            return ident, pts + meios
        seta = next((d for d in getattr(pav, "desenhos", ()) if d.id == ident and d.tipo in DESENHOS_COM_GRIP), None)
        if seta is not None:                             # pedido de 10/11/2026 04h59: início e ponta da seta (e chamadas)
            return ident, [tuple(p) for p in seta.pontos]
        furo = next((f for f in getattr(pav, "furos_viga", ()) if f.id == ident), None)
        if furo is not None:                             # pedido de 11/11/2026 18h27: inserção e giro do texto
            cantos = self.cantos_do_texto_do_furo(furo)
            return (ident, cantos) if cantos is not None else None
        eixo = next((x for x in self.edificio.eixos if x.id == ident), None)
        if eixo is not None:                             # pedido de 10/11/2026 05h11: as pontas do eixo de locação
            return ident, [tuple(p) for p in eixo.pontos]
        pilar = next((p for p in self.edificio.pilares if p.id == ident), None)
        from estructo.modelo.elementos import lance_no_nivel
        lance = lance_no_nivel(self.edificio, pilar, self.pavimento_ativo, preferir="chega") if pilar is not None else None
        if lance is None:
            return None
        return ident, [tuple(p) for p in contorno_do_pilar(pilar, lance)]

    def _mostrar_grips_vertice(self) -> None:
        gr.remover_itens(self.cena, self.grips_vertice)
        self.grips_vertice = []
        alvo = self.vertices_do_grip()
        if alvo is None:
            return
        self.grips_vertice = self.criar_grips(alvo[1], CORES.selecao_vista, z=Z_MARCADOR)

    def pegar_vertice(self, pos) -> bool:
        """Clique num grip de vértice: começa a arrastar o vértice (com os snaps)."""
        alvo = self.vertices_do_grip()
        if alvo is None:
            return False
        k = self.indice_do_grip(pos, self.grips_vertice)   # sobrepostos na tela: vale o mais perto no modelo
        if k is None:
            return False
        self._arrasto_vertice = (alvo[0], k, alvo[1])
        return True

    def arrastar_vertice(self, pos) -> None:
        ponto, _snap = self.resolver_ponto(pos)
        self.ponto_cursor = ponto
        self._previa_do_grip(*self._arrasto_vertice, ponto)

    def _texto_do_grip(self, ident: str):
        return next((d for p in self.edificio.pavimentos for d in getattr(p, "desenhos", ())
                     if d.id == ident and d.tipo == "Texto"), None) if self.edificio is not None else None

    def _previa_do_grip(self, ident: str, k: int, vertices, ponto) -> None:
        """Prévia do grip arrastado (ou do grip escolhido no clique-clique, J.15n) até `ponto`."""
        ponto = self._restringir_grip(ident, k, ponto)
        if ident.startswith("linha:"):                    # J.15n: a linha nova e as cotas dinâmicas
            a, b = self._linha_movida(vertices, k, ponto)
            caminho = QPainterPath()
            caminho.moveTo(*a)
            caminho.lineTo(*b)
            self.previa.setPath(caminho)
            self.previa.setVisible(True)
            origem = vertices[k] if k == 2 else (b if k == 0 else a)
            fim = ponto if k == 2 else (a if k == 0 else b)
            dx, dy = fim[0] - origem[0], fim[1] - origem[1]
            cm_ = lambda v: f"{v * 100:.1f}".replace(".", ",")      # noqa: E731
            self.cursorMudou.emit(f"DIST = {cm_(math.hypot(dx, dy))}  DX = {cm_(dx)}  DY = {cm_(dy)}  "
                                  f"ANG = {math.degrees(math.atan2(dy, dx)):.1f}°".replace(".", ","))
            if k < len(self.grips_vertice):
                self.grips_vertice[k].setPos(*ponto)
            return
        if self._grip_so_elastico(ident):
            # IU.F95 (Rodrigo, 14/12/2026 16h13 UTC): como no TQS, o grip da viga e do vértice do pilar só mostra a linha
            # elástica do ponto de origem até o cursor e as coordenadas; a planta se atualiza no clique final
            self.previa.setPath(QPainterPath())
            self.previa.setVisible(False)
            self._cota_com_o_grip(k, vertices, ponto)
            if k < len(self.grips_vertice):
                self.grips_vertice[k].setPos(*ponto)
            return
        novos = list(vertices)
        novos[k] = tuple(ponto)
        hachura = self._hachura_do_grip(ident)
        if hachura is not None:                           # 22/11/2026: o vértice movido ou o novo, no meio do lado
            n = len(hachura.pontos)
            novos = [tuple(q) for q in hachura.pontos]
            if k < n:
                novos[k] = tuple(ponto)
            else:
                novos.insert(k - n + 1, tuple(ponto))
        caminho = QPainterPath()
        caminho.moveTo(*novos[0])
        for q in novos[1:]:
            caminho.lineTo(*q)
        abertos = {v.id for p in self.edificio.pavimentos for v in (*p.vigas, *getattr(p, "desenhos", ()))} | \
            {x.id for x in self.edificio.eixos}
        if ident not in abertos or hachura is not None:
            caminho.closeSubpath()                        # pilar: seção fechada
        cota = next((d for p in self.edificio.pavimentos for d in getattr(p, "desenhos", ())
                     if d.id == ident and d.tipo.startswith("Cota ")), None)
        if cota is not None:                              # J.15g2: a prévia é a própria cota com o ponto novo
            g = self.geometria_da_cota(cota.tipo, novos, cota.orientacao)
            if g is not None:
                caminho = self._caminho_da_cota(g)[0]
        if self._furo_do_grip(ident) is not None:          # texto do furo: a linha de base girada ou movida
            a, b = vertices[0], vertices[1]
            if k == 0:
                a, b = tuple(ponto), (b[0] + ponto[0] - a[0], b[1] + ponto[1] - a[1])
            elif math.dist(ponto, a) > 1e-9:
                comp = math.dist(a, b)
                ang = math.atan2(ponto[1] - a[1], ponto[0] - a[0])
                b = (a[0] + comp * math.cos(ang), a[1] + comp * math.sin(ang))
            caminho = QPainterPath()
            caminho.moveTo(*a)
            caminho.lineTo(*b)
        if self._texto_do_grip(ident) is not None:        # J.15m: a caixa do texto movida, girada ou esticada
            caminho = QPainterPath()
            caixa = self._caixa_do_grip_de_texto(vertices, k, ponto)
            if caixa is not None:
                caminho.addPolygon(QPolygonF([QPointF(*q) for q in caixa]))
                caminho.closeSubpath()
        self.previa.setPath(caminho)
        self.previa.setVisible(True)
        if k < len(self.grips_vertice):
            self.grips_vertice[k].setPos(*ponto)

    def _grip_so_elastico(self, ident: str) -> bool:
        """IU.F95: viga e pilar (não o texto, a cota, o furo nem a hachura) só com a linha elástica."""
        if self.edificio is None or self._hachura_do_grip(ident) is not None or self._furo_do_grip(ident) is not None \
                or self._texto_do_grip(ident) is not None:
            return False
        return any(p.id == ident for p in self.edificio.pilares) or \
            any(v.id == ident for p in self.edificio.pavimentos for v in p.vigas)

    @staticmethod
    def _linha_movida(vertices, k: int, ponto):
        """J.15n: pontas (0 e 1) movem cada ponta; o meio (2) move a linha inteira."""
        a, b = tuple(vertices[0]), tuple(vertices[1])
        if k == 0:
            return tuple(ponto), b
        if k == 1:
            return a, tuple(ponto)
        dx, dy = ponto[0] - vertices[2][0], ponto[1] - vertices[2][1]
        return (a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy)

    def _restringir_grip(self, ident: str, k: int, ponto):
        """Pedido de 11/11/2026 09h04: o grip do eixo horizontal anda só em x; o do vertical, só em y (a mesma regra do
        comando de domínio, para a prévia mostrar onde a ponta vai parar)."""
        eixo = next((x for x in getattr(self.edificio, "eixos", None) or () if x.id == ident), None)
        if eixo is None or not 0 <= k < len(eixo.pontos):
            return ponto
        from estructo.modelo.comandos import ponto_do_grip_do_eixo
        return ponto_do_grip_do_eixo(eixo, k, ponto)

    def _aplicar_grip(self, ident: str, k: int, vertices, ponto) -> None:
        """Fim do grip: no modelo pela janela (Ctrl+Z desfaz); na linha de construção, aqui mesmo (ela é temporária)."""
        self.referencia_grip = vertices[k]
        if ident in self.pontos_auto_furo:               # texto do furo: o domínio mede do ponto automático
            self.referencia_grip = self.pontos_auto_furo[ident]
        if ident.startswith("linha:"):
            i = int(ident.split(":", 1)[1])
            a, b = self._linha_movida(vertices, k, ponto)
            if math.dist(a, b) > 1e-9 and 0 <= i < len(self.linhas_temporarias):
                self.linhas_temporarias[i] = (a, b)
                self.referencias = self._referencias_com_linhas()
                self.redesenhar_linhas()
            self._mostrar_grip()
            return
        self.verticeMovido.emit(ident, k, (float(ponto[0]), float(ponto[1])))

    def linha_em(self, pos) -> int | None:
        """J.15n: a linha de construção a até 3 px do clique (a mais perto)."""
        from estructo.geometria import poligonos as pg
        if not self.linhas_temporarias:
            return None
        m = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        px = self._modelo_no_pixel(float(pos.x()) + 3.0, float(pos.y()))
        folga = math.dist(m, px)
        perto = [(pg.distancia_ponto_segmento(m, a, b), i) for i, (a, b) in enumerate(self.linhas_temporarias)]
        d, i = min(perto)
        return i if d <= folga else None

    @staticmethod
    def _caixa_do_grip_de_texto(vertices, k: int, ponto):
        """Os 4 cantos da caixa do texto depois do grip k ir até `ponto` (mesma regra do domínio)."""
        (ix, iy), (rx, ry), (sx, sy) = vertices[:3]
        caixa = [(ix, iy), (rx, ry), (sx, sy), (ix + sx - rx, iy + sy - ry)]
        px, py = ponto
        if k == 0:
            return [(x + px - ix, y + py - iy) for x, y in caixa]
        if k == 1:
            if math.hypot(px - ix, py - iy) < 1e-9:
                return None
            giro = math.atan2(py - iy, px - ix) - math.atan2(ry - iy, rx - ix)
            c, s_ = math.cos(giro), math.sin(giro)
            return [(ix + (x - ix) * c - (y - iy) * s_, iy + (x - ix) * s_ + (y - iy) * c) for x, y in caixa]
        d2 = (sx - ix) ** 2 + (sy - iy) ** 2
        f = ((px - ix) * (sx - ix) + (py - iy) * (sy - iy)) / d2 if d2 > 1e-18 else 0.0
        return [(ix + (x - ix) * f, iy + (y - iy) * f) for x, y in caixa] if f > 0 else None

    def soltar_vertice(self, pos) -> None:
        """Fim do arrasto do vértice: o ponto novo vai para a janela (ação que o Ctrl+Z desfaz)."""
        if self._arrasto_vertice is None:
            return
        ponto, _snap = self.resolver_ponto(pos)
        ident, k, vertices = self._arrasto_vertice
        self._arrasto_vertice = None
        self.previa.setPath(QPainterPath())
        if math.dist(ponto, vertices[k]) < 1e-6:          # sem arrasto: clique no grip → clique-clique (J.15n)
            self._grip_pendente = (ident, k, vertices)
            self.cursorMudou.emit("Grip: clique a nova posição ou digite (x;y, @dx;dy); no grip de escala do texto, "
                                  "o número é o multiplicador (2 = 2x). Esc cancela.")
            return
        self._aplicar_grip(ident, k, vertices, ponto)

    def _grips_visiveis(self) -> list:
        grips = [*getattr(self, "grips_vertice", ()), *getattr(self, "grips_corte", ())]
        grips += [g for g in (getattr(self, "grip", None), getattr(self, "grip_dim", None)) if g is not None]
        return [g for g in grips if g.scene() is not None and g.isVisible()]

    def _brilho_dos_grips(self, pos) -> None:
        """Pedido de 11/11/2026 19h34: no elemento selecionado, o grip sob o mouse brilha (maior e claro): é o que o
        clique vai pegar."""
        if self.comando is not None and not self.cota_direta.isHidden():      # IU.TM3: a cota não fica na frente dos cliques do comando
            self.cota_direta.esconder()
        elif self.comando is None and self.cota_direta.isHidden() and self.grips_vertice and self.cota_ligada:
            self._mostrar_cota_direta()
        if self.cota_direta.editando:                    # a ponta que vai andar continua marcada
            return
        self.brilhar_grip(self.grip_sob_cursor(pos, self._grips_visiveis()) if self.comando is None else None)

    def largar_grip_pendente(self) -> None:
        """Larga o grip do clique-clique (e a prévia dele)."""
        if self._grip_pendente is not None:
            self._grip_pendente = None
            self.previa.setPath(QPainterPath())
            self._mostrar_cota_direta()
            if self.comando is None:
                self.auxiliar, self.referencia = None, None

    def referencia_no_grip(self) -> bool:
        """Pedido de 11/11/2026 19h38: com um grip escolhido (ou sendo arrastado), F pede um ponto de referência; o
        x;y digitado depois conta dele (sem F, o número digitado é o deslocamento na direção do mouse)."""
        if self.comando is not None:
            return False
        anterior = (self._grip_pendente, self._arrasto_vertice)
        if self._arrasto_vertice is not None:            # o arrasto vira clique-clique: soltar o botão não aplica
            self._grip_pendente, self._arrasto_vertice = self._arrasto_vertice, None
        if not self._grip_pendente_vale():
            self._grip_pendente, self._arrasto_vertice = anterior
            return False
        self.auxiliar, self.pontos_auxiliares, self.referencia = "referencia", [], None
        self.cursorMudou.emit("Referência: clique o ponto de referência")
        return True

    def _grip_pendente_vale(self) -> bool:
        """O grip pendente só vale enquanto o mesmo elemento continua o escolhido, com os mesmos vértices (a seleção
        mudou pela árvore ou pelo 3D, um comando dividiu ou apagou, Ctrl+Z: o grip é largado e o clique é normal)."""
        if self._grip_pendente is None:
            return False
        ident, _k, vertices = self._grip_pendente
        atual = self.vertices_do_grip()
        if atual is None or atual[0] != ident or [tuple(v) for v in atual[1]] != [tuple(v) for v in vertices]:
            self.largar_grip_pendente()
            return False
        return True

    def concluir_grip_pendente(self, ponto) -> None:
        """J.15n: destino do grip do clique-clique (clique ou valor digitado)."""
        ident, k, vertices = self._grip_pendente
        self._grip_pendente = None
        self.auxiliar, self.referencia = None, None
        self.previa.setPath(QPainterPath())
        if math.dist(ponto, vertices[k]) < 1e-6:
            self._mostrar_grip()
            return
        self._aplicar_grip(ident, k, vertices, ponto)

    # --- a cota da viga escolhida (IU.TM3) ----------------------------------------------------------------------------
    def ligar_cota_direta(self, ligada: bool) -> None:
        self.cota_ligada = ligada
        self._mostrar_cota_direta()

    def _mostrar_cota_direta(self) -> None:
        if self._aquecendo:
            return
        alvo = self.vertices_do_grip() if self.cota_ligada and not self.modo_plotagem and self.comando is None else None
        if alvo is None or not self._eh_viga(alvo[0]):
            self.cota_direta.esconder()
            self._eixo_da_cota = None
            return
        self._eixo_da_cota = alvo[1]
        self.cota_direta.mostrar(alvo[0], sum(math.dist(a, b) for a, b in zip(alvo[1], alvo[1][1:])))
        self._por_a_cota_direta()
        if self.cota_direta.editando:                    # os grips foram refeitos: a ponta que anda volta a brilhar
            self._marcar_ponta_da_cota()

    def _eh_viga(self, ident: str) -> bool:
        return any(v.id == ident for p in self.edificio.pavimentos if p.id == self.pavimento_ativo for v in p.vigas)

    def _por_a_cota_direta(self, *_args) -> None:
        """Ao lado do trecho mais comprido, do lado de baixo ou da direita, com folga para a largura da viga."""
        eixo = getattr(self, "_eixo_da_cota", None)
        if not eixo or self.cota_direta.isHidden():
            return
        a, b = max(zip(eixo, eixo[1:]), key=lambda t: math.dist(*t))
        p, q = (self.canvas.mapFromScene(QPointF(*c)) for c in (a, b))
        dx, dy = q.x() - p.x(), q.y() - p.y()
        d = math.hypot(dx, dy) or 1.0
        n = (-dy / d, dx / d)
        if n[1] < 0 or (abs(n[1]) < 1e-6 and n[0] < 0):
            n = (-n[0], -n[1])
        afasta = 24.0 + abs(n[0]) * self.cota_direta.width() / 2
        # a um terço: no meio do trecho costumam ficar os títulos das lajes e as cotas
        self.cota_direta.por_no_meio(p.x() + dx / 3 + n[0] * afasta, p.y() + dy / 3 + n[1] * afasta)

    def _marcar_ponta_da_cota(self) -> None:
        """Com o campo da cota aberto, brilha o grip da ponta que vai andar."""
        ponta = self.cota_direta.ponta
        grips = self.grips_vertice
        self.brilhar_grip(None if ponta is None or not grips else grips[0 if ponta == 0 else -1])

    def _cota_com_o_grip(self, k: int, vertices, ponto) -> None:
        """Com a ponta na mão, a cota mostra o comprimento que a viga vai ter."""
        if self.cota_direta.isHidden():
            return
        novos = [tuple(ponto) if i == k else tuple(v) for i, v in enumerate(vertices)]
        self.cota_direta.escrever(sum(math.dist(a, b) for a, b in zip(novos, novos[1:])))
        self._por_a_cota_direta()

    def _mostrar_grip(self) -> None:
        self._mostrar_grips_corte()
        self._mostrar_grips_vertice()
        self._mostrar_cota_direta()
        self._mostrar_trecho()
        ident = self.elemento_do_grip()
        self.grip.setVisible(ident is not None)
        if ident is not None:
            self.grip.setPos(self.rotulos[ident].pos())
            caneta = QPen(QColor(CORES.selecao_vista), 1.2)
            caneta.setCosmetic(True)
            self.grip.setPen(caneta)
            self.grip.setBrush(QColor(CORES.selecao_vista).lighter(160))
        dim = self._dimensao_do_grip(ident)
        self.grip_dim.setVisible(dim is not None)
        if dim is not None:
            self.grip_dim.setPos(self._ponto_do_grip_dim(dim[0]))
            self.grip_dim.setPen(self.grip.pen())
            self.grip_dim.setBrush(self.grip.brush())

    def _dimensao_do_grip(self, ident: str | None):
        """(texto, linha de cima) da dimensão visível do elemento com grip; None se não há."""
        if ident is None or ident not in self.rotulos_dim:
            return None
        dim = self.rotulos_dim[ident]
        return dim if dim[0].isVisible() else None

    @staticmethod
    def _ponto_do_grip_dim(dim) -> QPointF:
        r = dim.boundingRect()
        return dim.mapToScene(QPointF(r.left() - r.height() / 2, r.center().y()))   # à esquerda, sem cobrir o texto

    def _no_grip(self, grip, pos) -> bool:
        return self.no_grip_item(grip, pos)

    def no_grip(self, pos) -> bool:
        return self._no_grip(self.grip, pos)

    def no_grip_dim(self, pos) -> bool:
        return self._no_grip(self.grip_dim, pos)

    def pegar_grip(self, pos, restaurar: bool = False) -> bool:
        """Clique no grip: começa a arrastar o título (a dimensão vai junto); no losango da dimensão, só ela. Com
        Ctrl, volta à posição automática."""
        no_titulo = self.no_grip(pos)
        if not no_titulo and not self.no_grip_dim(pos):
            return False
        ident = self.elemento_do_grip()
        el = self._elemento_do_titulo(ident)
        if not no_titulo:                                  # grip da dimensão (pedido de 10/11/2026)
            if restaurar:
                if el is not None and el.deslocamento_dimensao is not None:
                    self.rotuloMovido.emit(ident + pl.SUFIXO_DIMENSAO, None)
                return True
            antes = el.deslocamento_dimensao if el is not None and el.deslocamento_dimensao else (0.0, 0.0)
            antes = pl.deslocamento_na_escala(antes, self.escala_vista)     # gravado em 1:50 (04/12/2026)
            self._arrasto_rotulo = (ident + pl.SUFIXO_DIMENSAO, self._modelo_no_pixel(float(pos.x()), float(pos.y())),
                                    tuple(antes))
            return True
        if restaurar:
            if el is not None and getattr(el, self.campo_do_titulo(ident), None) is not None:   # já automático: nada
                self.rotuloMovido.emit(ident, None)
            return True
        titulo = self.rotulos[ident]
        self._arrasto_rotulo = (ident, self._modelo_no_pixel(float(pos.x()), float(pos.y())), (titulo.pos().x(), titulo.pos().y()))
        return True

    def arrastar_rotulo(self, pos) -> None:
        ident, inicio, origem = self._arrasto_rotulo
        p = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        novo = QPointF(origem[0] + p[0] - inicio[0], origem[1] + p[1] - inicio[1])
        dono = pl.elemento_da_dimensao(ident)
        self.marcar_sujo(dono or ident)                    # MS.2: o título mexido na tela é refeito no redesenho
        if dono is not None:                               # só a dimensão anda, dentro do título
            dim, sup = self.rotulos_dim[dono]
            self._colocar_dimensao(self.rotulos[dono], dim, sup, (novo.x(), novo.y()))
            self.grip_dim.setPos(self._ponto_do_grip_dim(dim))
            return
        self.rotulos[ident].setPos(novo)
        self.grip.setPos(novo)
        dim = self._dimensao_do_grip(ident)
        if dim is not None:
            self.grip_dim.setPos(self._ponto_do_grip_dim(dim[0]))

    def soltar_rotulo(self, pos) -> None:
        """Fim do arrasto: o deslocamento novo (o antigo mais o arrasto) vai para o modelo (comando que se desfaz)."""
        if self._arrasto_rotulo is None:
            return
        self.arrastar_rotulo(pos)
        ident, inicio, _origem = self._arrasto_rotulo
        self._arrasto_rotulo = None
        p = self._modelo_no_pixel(float(pos.x()), float(pos.y()))
        dx, dy = p[0] - inicio[0], p[1] - inicio[1]
        if math.hypot(dx, dy) * self._escala < 1.0:       # menos de 1 px: foi só um clique
            if self.trecho_escolhido is not None and self.trecho_escolhido[0] == ident:
                self.trecho_escolhido = None              # 13/12/2026: o título volta à viga inteira (TQS V26)
                self._mostrar_trecho()
                self.elementoClicado.emit(ident, False)
            return
        dono = pl.elemento_da_dimensao(ident)
        el = self._elemento_do_titulo(dono or ident)
        campo = "deslocamento_dimensao" if dono is not None else self.campo_do_titulo(ident)
        antes = getattr(el, campo, None) if el is not None else None
        if antes is None and campo == "deslocamento_titulo":     # VI.10e4: o título da rampa sai do lado da seta
            f = next((x for x in self.figuras if x.elemento_id == ident and x.camada == "ativo"), None)
            antes = f.titulo_automatico if f is not None else None
        antes = antes or (0.0, 0.0)
        # título e dimensão: o arrasto da vista 1:N vai gravado em 1:50 (dimensão 04/12, título 05/12/2026)
        dx, dy = pl.deslocamento_gravado((dx, dy), self.escala_vista)
        self.rotuloMovido.emit(ident, (antes[0] + dx, antes[1] + dy))

    def _elemento_do_titulo(self, ident: str):
        """Pilar do edifício, ou viga ou laje do pavimento ativo (no pavimento-tipo é o mesmo elemento em todas as
        ocorrências), dono do título com grip."""
        if self.edificio is None:
            return None
        pilar = next((p for p in self.edificio.pilares if p.id == ident), None)
        if pilar is not None:
            return pilar
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_ativo), None)
        return next((e for e in (*pav.vigas, *pav.lajes) if e.id == ident), None) if pav else None

    # --- J.6 (5.1, MOD-04): marcadores da consistência ------------------------------------------------------------
    def definir_marcadores(self, marcadores) -> None:
        """Ocorrências da consistência com lugar na planta; só as do pavimento ativo aparecem. O clique no marcador
        escolhe o elemento (dado 4, como o clique no próprio elemento) e a dica mostra a mensagem."""
        novos = list(marcadores)
        if novos == self.marcadores_consistencia and self.itens_marcadores and all(
                item.scene() is self.cena for item in self.itens_marcadores):
            return                          # J.7: os mesmos marcadores já desenhados
        self.marcadores_consistencia = novos
        self._desenhar_marcadores()

    def apontar_erro(self, ponto, pos=None) -> None:
        """Liga a linha elástica do ponto do erro (m) até o cursor; `pos` (pixel) é o cursor, senão o último."""
        self.alvo_erro = (float(ponto[0]), float(ponto[1]))
        caneta = QPen(QColor(CORES.vermelho), 1.5, Qt.PenStyle.DashLine)
        caneta.setCosmetic(True)
        self.linha_erro.setPen(caneta)
        if pos is None:
            pos = self.canvas.mapFromGlobal(QCursor.pos())
            if not self.canvas.rect().contains(pos):
                pos = self.canvas.rect().center()
        self._esticar_linha_erro(QPointF(pos))
        self.linha_erro.setVisible(True)

    def largar_erro(self) -> None:
        self.alvo_erro = None
        self.linha_erro.setPath(QPainterPath())
        self.linha_erro.setVisible(False)

    def _esticar_linha_erro(self, pos) -> None:
        if self.alvo_erro is None:
            return
        cursor = self.canvas.mapToScene(QPointF(pos).toPoint())
        caminho = QPainterPath()
        caminho.moveTo(*self.alvo_erro)
        caminho.lineTo(cursor)
        self.linha_erro.setPath(caminho)

    def _desenhar_marcadores(self) -> None:
        for item in self.itens_marcadores:
            if item.scene() is not None:
                self.cena.removeItem(item)
        self.itens_marcadores = []
        for m in self.marcadores_consistencia:
            # a laje aberta (C-07) já tem o título vermelho como marcador na planta; o "!" só cobriria o título
            if m.pavimento_id != self.pavimento_ativo or m.codigo in ("C-07", "C-08"):
                continue
            bola = self.bola_de_aviso(m.ponto, CORES.vermelho if m.severidade == "erro" else CORES.ambar, m.mensagem)
            bola.setData(1, "marcador")
            bola.setData(4, m.ids[0] if m.ids else "")
            bola.setData(8, m.chave)
            self.cena.addItem(bola)
            self.itens_marcadores.append(bola)

    def bola_de_aviso(self, ponto, cor: str, dica: str, pai=None):
        """O círculo com «!» da consistência (tamanho de tela fixo), no ponto do modelo; também o da cortina que não
        passa (P.6h9c)."""
        fonte = QFont(self._fonte_base())
        fonte.setBold(True)
        fonte.setPixelSize(MARCADOR_CONSISTENCIA_PX - 4)
        raio = MARCADOR_CONSISTENCIA_PX / 2
        bola = QGraphicsEllipseItem(-raio, -raio, 2 * raio, 2 * raio, pai)
        bola.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)   # tamanho de tela fixo
        bola.setPos(QPointF(*ponto))
        bola.setBrush(QBrush(QColor(cor)))
        bola.setPen(QPen(QColor("#FFFFFF"), 1.5))
        bola.setZValue(Z_MARCADOR - 1)
        bola.setToolTip(dica)
        sinal = QGraphicsSimpleTextItem("!", bola)
        sinal.setFont(fonte)
        sinal.setBrush(QBrush(QColor("#FFFFFF")))
        r = sinal.boundingRect()
        sinal.setPos(-r.width() / 2, -r.height() / 2)
        return bola

    def marcador_em(self, pos):
        """Marcador da consistência no pixel (ou None)."""
        for item in self.canvas.items(round(pos.x()), round(pos.y())):
            dono = _pai_do_item(item) or item
            if dono.data(1) == "marcador":
                return next((m for m in self.marcadores_consistencia if m.chave == dono.data(8)), None)
        return None

    filtro_tipos: frozenset | None = None   # tipos do modelo que o filtro de seleção deixa escolher (None: todos)
    referencial: Referencial = Referencial()   # J.19c: origem compartilhada do projeto
    coordenadas_compartilhadas: bool = False   # J.19c: a barra de estado mostra (e #x;y lê) a compartilhada

    def iniciar_ponto_da_origem(self) -> None:
        """J.19c: Transformação global › Ponto conhecido: o próximo clique (com as capturas) é o ponto cujas
        coordenadas no sistema compartilhado o usuário vai digitar."""
        self.ativar_selecionar()
        self.comando = "origem"
        self._atualizar_selecionar()
        self.cursorMudou.emit("Origem compartilhada: clique o ponto conhecido (ex.: o cruzamento dos eixos A e 1)")

    def passa_no_filtro(self, ident: str) -> bool:
        if not self._layer_deixa_escolher(ident):          # IU.LM1: layer oculto, congelado ou bloqueado
            return False
        if self.filtro_tipos is None:
            return True
        if self.edificio is None:
            return False
        from estructo.modelo.comandos import ComandoRecusado, localizar
        from estructo.modelo.enchimentos import objeto_da_laje
        if objeto_da_laje(ident) is not None:           # P.14: cubeta e vigotas justapostas seguem o filtro das lajes
            return bool({"Cubeta", "Laje"} & set(self.filtro_tipos))
        if "#carga:" in ident:                          # 23/11/2026: carga de dentro da laje ou da viga
            return bool({"Carga", "Laje", "Viga"} & set(self.filtro_tipos))
        try:
            return localizar(self.edificio, ident)[0] in self.filtro_tipos
        except ComandoRecusado:
            return False

    def elemento_em(self, pos) -> str:
        """ID do elemento do pavimento ativo no pixel (o de cima, o mesmo que o brilho mostra); senão o mais perto num
        raio de 5 px. Sem prioridade por tipo (D-65, Eng. Rodrigo em 11/11/2026 19h03: "a seleção se dará pelo brilho
        de seleção ou pelo clique sobre ou próximo do elemento")."""
        # pedido de 11/11/2026 19h16: com o filtro de seleção, só os tipos dele se escolhem (clique, brilho, caixa)
        def ident(item) -> str:
            if _e_corpo_de_laje(item):
                return ""                               # 13/12/2026: a laje só se escolhe pelo título (TQS V26)
            i = item.data(11) or _ident_do_item(item)   # 11: a seção escrita no trecho da viga (escolhe o trecho)
            return i if i and self.passa_no_filtro(i) else ""
        # IU.F88 (14/12/2026, «a pré-seleção não funciona sempre»): a cota, o eixo ou a carga que passa por cima do pilar
        # ou da viga tomava o pixel, e o pilar não brilhava nem se escolhia. Como no TQS, com o cursor dentro de um
        # elemento estrutural, ele vence o desenho por cima; fora dele, o desenho se escolhe como antes
        estruturais = self._ids_estruturais()
        px, py = round(pos.x()), round(pos.y())
        no_pixel = [i for i in (ident(it) for it in self.canvas.items(px, py)) if i]
        if no_pixel and no_pixel[0] not in estruturais:
            dentro = next((i for i in no_pixel if i in estruturais), None)
            if dentro is not None:
                return dentro
        return self.ident_no_pixel(pos, ident, RAIO_CLIQUE_PX)

    def _ids_estruturais(self) -> frozenset:
        """Ids dos elementos estruturais da planta (os que brilham), guardados até as figuras mudarem."""
        guardado = getattr(self, "_estruturais_guardados", None)
        if guardado is not None and guardado[0] is self.figuras:
            return guardado[1]
        ids = frozenset(f.elemento_id for f in self.figuras if f.camada == "ativo"
                        and f.tipo in ("Pilar", "Viga", "Laje", "Abertura")) | frozenset(self.contornos_furo_viga)
        self._estruturais_guardados = (self.figuras, ids)
        return ids
