"""Anotações do núcleo 2D (P.1e1, ADR-0007): o desenho de textos, níveis, inclinações, notas, títulos, hachuras,
nuvens, chamadas, tags e cotas, que a planta de fôrmas usa desde a J.3h e que as outras aplicações do editor (a vista
do documento, o detalhe típico, as armaduras) passam a usar igual.

A geometria das cotas continua no domínio (`estructo.desenho.cotas`); aqui fica o traço na cena. Textos e símbolos
estão em mm de papel e chegam ao modelo pela escala da vista (`pl.altura_no_modelo`).

Ganchos da aplicação (com padrão neutro): `estilo_projeto` (estilo de cota e cores), `texto_do_nivel(d)`,
`z_anotacao`, `z_hachura` e `mostrar_cadeado`; as cores das partes vêm do esquema (`EstilosNucleo.cor_parte`).
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsPathItem, QGraphicsRectItem, QGraphicsTextItem)

from estructo import planta as pl
from estructo import unidades as un
from estructo.desenho import padroes_hachura as ph
from estructo.estilo_planta import EstiloPlanta
from estructo.modelo.elementos import ALTURA_ESCALA_MM, ALTURA_TITULO_MM, FONTE_PADRAO, fonte_na_tela
from estructo_ui.desenho2d.texto_romans import TextoCad
from estructo_ui.tema import CORES

# J.3h: medidas dos símbolos em mm de papel (seguem a escala do desenho, como os títulos)
SIMBOLO_NIVEL_PLANTA_MM = {"raio": 1.6, "texto": 2.0, "folga": 1.0}
SETA_INCLINACAO_MM = {"comprimento": 2.5, "largura": 1.2, "folga_texto": 0.8}
# pedidos de 10/11/2026 04h59 a 05h01, em mm de papel: título da planta, nuvem de revisão, chamada e tag
TITULO_PLANTA_MM = {"entrelinha": 2.5}
NUVEM_MM = {"arco": 6.0}     # corda de cada arco da nuvem (a flecha e a caligrafia em estructo/desenho/nuvem_revisao)
CHAMADA_MM = {"seta_comprimento": 2.5, "seta_largura": 1.2, "circulo": 1.0, "ponto": 0.6, "patamar": 2.0,
              "folga": 1.0}
# estilo da borda da nota (padrão de traços em larguras da caneta)
PADROES_BORDA = {"Tracejada": [8.0, 4.0], "Pontilhada": [1.0, 3.0], "Traço-ponto": [12.0, 3.0, 1.0, 3.0]}
FOLGA_NOTA_MM = 1.5
TEXTO_NOTA = "#1E2633"                         # texto da nota: escuro sobre o fundo claro, em vista clara ou escura
# Nível da laje em corte: triângulo de 15 × 15 cm com a ponta no nível, haste de 7,5 cm, chamada de 67,5 cm, texto de
# 13,5 cm a 3,375 cm acima da chamada.
SIMBOLO_NIVEL_MM = {"triangulo": 2.0, "haste": 1.0, "chamada": 9.0, "texto": 1.8, "folga_texto": 0.45}
# padrão da hachura do esquema → padrão do Qt (espaçamento em pixels de tela, como a hachura clara)
ESTILOS_HACHURA = {"Sólida": Qt.BrushStyle.SolidPattern, "Diagonal": Qt.BrushStyle.BDiagPattern,
                   "Diagonal invertida": Qt.BrushStyle.FDiagPattern, "Cruzada": Qt.BrushStyle.CrossPattern,
                   "Cruzada diagonal": Qt.BrushStyle.DiagCrossPattern, "Horizontal": Qt.BrushStyle.HorPattern,
                   "Vertical": Qt.BrushStyle.VerPattern, "Pontilhada": Qt.BrushStyle.Dense6Pattern,
                   "Terra": Qt.BrushStyle.BDiagPattern, "Solo": Qt.BrushStyle.BDiagPattern}     # Q.9g2: na tela, o EARTH vira a diagonal
# (desde 22/11/2026 a tela traça as linhas do padrão do CAD, `estructo.desenho.padroes_hachura`; o pincel fica para a
# sólida e para o padrão denso demais na escala)


def caminho_da_cota(g, simbolo: str, tam: float) -> tuple[QPainterPath, QPainterPath]:
    """Linhas, arcos e símbolos de uma cota (11/11/2026): (traços, preenchidos), em metros do modelo; `tam` é o
    tamanho do símbolo já em metros (mm de papel × escala)."""
    tracos, cheios = QPainterPath(), QPainterPath()
    for a, b in g.linhas:
        tracos.moveTo(*a)
        tracos.lineTo(*b)
    for (cx, cy), r, inicio, varredura in g.arcos:
        ret = QRectF(cx - r, cy - r, 2 * r, 2 * r)
        t0 = math.radians(inicio)
        tracos.moveTo(cx + r * math.cos(t0), cy + r * math.sin(t0))
        tracos.arcTo(ret, -inicio, -varredura)           # a cena tem o y para cima: o anti-horário vira horário
    simbolo = getattr(g, "simbolo", "") or simbolo      # 21/11/2026: a cota acumulada tem o símbolo próprio
    for (x, y), graus in g.simbolos:
        t = math.radians(graus)
        u = (math.cos(t), math.sin(t))
        n = (-u[1], u[0])
        if simbolo in ("Tick arquitetônico", "Oblíquo"):
            d = tam / 2
            k = ((u[0] + n[0]) / math.sqrt(2), (u[1] + n[1]) / math.sqrt(2))   # 45° com a linha
            tracos.moveTo(x - k[0] * d, y - k[1] * d)
            tracos.lineTo(x + k[0] * d, y + k[1] * d)
        elif simbolo == "Seta alongada":                # cota acumulada: seta aberta comprida (3 × o tamanho)
            base = (x - u[0] * 3 * tam, y - u[1] * 3 * tam)
            w = tam / 4
            tracos.moveTo(base[0] + n[0] * w, base[1] + n[1] * w)
            tracos.lineTo(x, y)
            tracos.lineTo(base[0] - n[0] * w, base[1] - n[1] * w)
        elif simbolo.startswith("Seta"):
            base = (x - u[0] * tam, y - u[1] * tam)
            w = tam / 6 if simbolo != "Seta aberta" else tam / 4
            p1 = (base[0] + n[0] * w, base[1] + n[1] * w)
            p2 = (base[0] - n[0] * w, base[1] - n[1] * w)
            alvo = cheios if simbolo == "Seta cheia" else tracos
            alvo.moveTo(*p1)
            alvo.lineTo(x, y)
            alvo.lineTo(*p2)
            if simbolo != "Seta aberta":
                alvo.closeSubpath()
        elif simbolo.startswith("Ponto"):
            r = tam / 4
            (cheios if simbolo == "Ponto" else tracos).addEllipse(QPointF(x, y), r, r)
    return tracos, cheios




class AnotacoesNucleo:
    """Mistura da vista base: precisa de `self.cena`, `self.canvas`, `self.escala_vista`, `self.modo_plotagem`,
    `self.denominador()` e `self._anotacao` (núcleo)."""

    estilo_projeto: EstiloPlanta = EstiloPlanta()
    # âncora de baixo pela linha de base do texto (como no DXF e no PDF): ligada no editor de armaduras
    # (`VistaDocumento`, pedido de 23/11/2026); a planta do modelador segue com o pé da caixa do texto
    texto_pela_base: bool = False
    z_anotacao = 5.0
    z_hachura = 0.5
    mostrar_cadeado = True       # J.15g1; o documento solto não tem cota paramétrica (D-135)

    def texto_do_nivel(self, d) -> str:
        """O texto do nível: o digitado; sem ele, a aplicação diz a cota (a planta usa a do pavimento)."""
        return d.texto or "+0,00"

    def texto_exibido(self, d) -> str:
        """G.18: o texto do Texto e do Título como sai no desenho; a planta troca os campos ({PAVIMENTO}, {nivel},
        {escala}) pelos dela (`titulos_planta.resolver_campos`)."""
        return d.texto

    def _mm_vista(self, v: float) -> float:
        return pl.altura_no_modelo(v, self.escala_vista)

    def geometria_da_cota(self, tipo: str, pontos, orientacao: str = "", exibido: str = "", modo: str = "",
                          deslocamento: float = 0.0):
        """Geometria da cota no estilo do projeto e na escala da vista (texto e símbolos em mm de papel). `exibido`: o
        texto próprio da cota ("<>" = a medida), para saber se ele cabe entre as linhas de chamada (J.15g4)."""
        from estructo.desenho import cotas as ct
        return ct.geometria(tipo, pontos, self.parametros_cota(), self._mm_vista, orientacao, exibido, modo,
                            deslocamento)

    def parametros_cota(self):
        """O estilo de cota desta vista para a geometria: o do projeto (planta de fôrmas); os documentos de detalhe
        trocam pelo dos detalhes (`estilos_cota.DETALHE`)."""
        from estructo.desenho import cotas as ct
        return ct.ParametrosCota.do_estilo(self.estilo_projeto)


    def _caminho_da_cota(self, g) -> tuple[QPainterPath, QPainterPath]:
        est = self.estilo_projeto
        return caminho_da_cota(g, est.cota_simbolo, self._mm_vista(est.cota_simbolo_mm))

    def _desenhar_cota(self, d, mapa, raiz, itens, fonte) -> None:
        from estructo.desenho import cotas as ct
        est = self.estilo_projeto
        pontos, perdida = ct.pontos_da_cota(d, mapa)
        g = self.geometria_da_cota(d.tipo, pontos, d.orientacao, d.texto or "", getattr(d, "modo_cota", ""),
                                   float(getattr(d, "deslocamento_texto", 0.0) or 0.0))
        if g is None:                                   # revisor J.12: a cota nunca some; sem medida, fica perdida
            perdida = True
            g = self.geometria_da_cota(d.tipo, pontos, "", d.texto or "")
        if g is None:
            g = ct.GeometriaCota(0.0, "?", tuple(pontos[-1]), 0.0,
                                 [(tuple(a), tuple(b)) for a, b in zip(pontos, pontos[1:])])
        vermelho = CORES.vermelho if not self.modo_plotagem else self.cor_parte("Cota", "linha")
        cor = QColor(vermelho if perdida else (est.cota_cor or self.cor_parte("Cota", "linha")))     # J.14b
        cor_texto = QColor(vermelho if perdida else (est.cota_cor_texto or self.cor_parte("Cota", "texto")))
        tracos, cheios = self._caminho_da_cota(g)
        raiz.setPath(tracos)
        raiz.setData(6, cor.name())                     # a seleção devolve as linhas a esta cor
        caneta = QPen(cor, 1.0, Qt.PenStyle.DashLine if perdida else Qt.PenStyle.SolidLine)
        caneta.setCosmetic(True)
        raiz.setPen(caneta)
        if not cheios.isEmpty():
            preenchido = QGraphicsPathItem(cheios, raiz)
            preenchido.setPen(Qt.PenStyle.NoPen)
            preenchido.setBrush(cor)
            preenchido.setData(5, "cheio")
            itens.append(preenchido)
        conteudo = g.texto if not d.texto else d.texto.replace("<>", g.texto)
        if perdida and not conteudo.endswith("?"):      # além da cor: tracejada e com "?" (revisor J.12)
            conteudo += " ?"
        familia, negrito_da_fonte = fonte_na_tela(est.cota_fonte)
        fonte.setFamily(familia)
        fonte.setBold(bool(est.cota_negrito) or negrito_da_fonte)
        fonte.setItalic(bool(est.cota_italico))
        linhas = conteudo.split("\n")
        altura = self._mm_vista(est.cota_texto_mm)
        for k, linha in enumerate(reversed(linhas)):     # de baixo para cima: a última linha encosta na cota
            t = TextoCad(linha, raiz)
            t.setFont(fonte)
            t.setBrush(cor_texto)
            bw, bh = t.boundingRect().width(), t.boundingRect().height()
            t.setTransform(QTransform().rotate(-g.angulo_texto).translate(-bw / 2, -bh))
            fator = self._anotacao(t, est.cota_texto_mm, t.font())
            na = math.radians(g.angulo_texto + 90.0)
            dy = k * altura * 1.6
            t.setPos(g.ponto_texto[0] + math.cos(na) * dy, g.ponto_texto[1] + math.sin(na) * dy)
            t.setData(5, "texto_cota")
            t.setData(7, cor_texto.name())                # cor do texto do estilo fora da seleção
            itens.append(t)
            if k == 0 and not self.modo_plotagem and self.mostrar_cadeado:   # J.15g1: cadeado à direita do texto
                self._desenhar_cadeado(d, g, bw * fator / 2, raiz, itens, cor_texto)
        raiz.setData(5, "cota_perdida" if perdida else "cota")

    def _desenhar_cadeado(self, d, g, meia_largura: float, raiz, itens, cor) -> None:
        """J.15g1 (pedido de 11/11/2026 01h56): cadeado fechado (paramétrica) ou aberto (comum) ao lado do texto da
        cota, na direção do texto; só no modelador e na verificação (não vai para a fôrma). O clique nele alterna."""
        from estructo.desenho import cotas as ct
        corpo, alca = ct.cadeado(ct.cota_parametrica(d))
        a = math.radians(g.angulo_texto)
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        avanco = meia_largura + self._mm_vista(ct.CADEADO_MM["folga"])
        if getattr(g, "texto_fora", False):               # J.15g4: texto fora, à esquerda: o cadeado vai além dele
            avanco = -(avanco + self._mm_vista(ct.CADEADO_MM["largura"]))
        o = (g.ponto_texto[0] + u[0] * avanco, g.ponto_texto[1] + u[1] * avanco)

        m = self._mm_vista(1.0)                         # 1 mm de papel no modelo

        def p(q):
            x, y = q[0] * m, q[1] * m
            return QPointF(o[0] + u[0] * x + n[0] * y, o[1] + u[1] * x + n[1] * y)

        caminho = QPainterPath()
        caminho.addPolygon(QPolygonF([p(q) for q in corpo]))
        caminho.closeSubpath()
        for linha in alca:
            caminho.moveTo(p(linha[0]))
            for q in linha[1:]:
                caminho.lineTo(p(q))
        item = QGraphicsPathItem(caminho, raiz)
        caneta = QPen(cor, 1.0)
        caneta.setCosmetic(True)
        item.setPen(caneta)
        item.setData(5, "cadeado")
        item.setData(2, d.id)
        item.setToolTip("Cota paramétrica (cadeado fechado): clique para soltar" if ct.cota_parametrica(d)
                        else "Cota comum (cadeado aberto): clique para amarrar aos vértices")
        itens.append(item)

    def cadeado_em(self, pos) -> str:
        """J.15g1: ID da cota cujo cadeado está sob o pixel (com 3 px de folga; o mais perto, se houver mais de um),
        senão ""."""
        cena = self.canvas.mapToScene(QPoint(round(pos.x()), round(pos.y())))
        folga = 3.0 / max(self.canvas.transform().m11(), 1e-12)
        melhor, dmin = "", None
        # M7 (13/12/2026): só os itens cuja caixa encosta no quadrado da folga (o índice da cena), não os 8 mil do
        # pavimento a cada clique (15 ms na OBRA-7). Quem passa no teste abaixo tem a caixa do caminho, contida na
        # caixa do item, a até `folga` do clique: está sempre entre eles. A ordem é a mesma de `items()`.
        r = folga * 1.01 + 1e-9
        perto = self.cena.items(QRectF(cena.x() - r, cena.y() - r, 2 * r, 2 * r),
                                Qt.ItemSelectionMode.IntersectsItemBoundingRect, Qt.SortOrder.DescendingOrder)
        for item in perto:
            if item.data(5) == "cadeado" and item.isVisible():
                # o retângulo do caminho (o sceneBoundingRect soma a caneta cosmética de 1 em unidades do modelo)
                caixa = item.mapRectToScene(item.path().boundingRect())
                if caixa.adjusted(-folga, -folga, folga, folga).contains(cena):
                    d = math.dist((caixa.center().x(), caixa.center().y()), (cena.x(), cena.y()))
                    if dmin is None or d < dmin:
                        melhor, dmin = item.data(2), d
        return melhor

    @staticmethod
    def texto_inclinacao(valor: float) -> str:
        """ "i = 8,33%": até duas casas, sem zeros à direita."""
        texto = un.formatar_numero(valor, 2)
        if "," in texto:
            texto = texto.rstrip("0").rstrip(",")
        return f"i = {texto}%"


    def texto_escala_titulo(self) -> str:
        """Segunda linha do título da planta: a escala da vista (muda com ela)."""
        return f"ESCALA 1/{int(round(self.denominador()))}"

    @staticmethod
    def _caneta_borda(cor: QColor, estilo: str, largura: float) -> QPen:
        """Caneta da borda da nota no estilo escolhido (largura em unidades do item, não cosmética)."""
        if estilo == "Sem borda":
            return QPen(Qt.PenStyle.NoPen)
        caneta = QPen(cor, max(largura, 1e-9))
        padrao = PADROES_BORDA.get(estilo)
        if padrao:
            caneta.setDashPattern(padrao)
        return caneta

    @staticmethod
    def _caneta_da_borda_da_hachura(d, cor: QColor, mm) -> QPen:
        """A borda da hachura (pedido de 22/11/2026 21h04): cor própria ou a das linhas, espessura em mm de papel (0 =
        a linha fina da tela, como antes), estilo da borda ou sem borda."""
        estilo = getattr(d, "borda_hachura", "Contínua")
        if estilo == "Sem borda":
            return QPen(Qt.PenStyle.NoPen)
        tinta = QColor(d.cor_borda) if getattr(d, "cor_borda", "") else QColor(cor)
        espessura = float(getattr(d, "espessura_borda_hachura", 0.0) or 0.0)
        caneta = QPen(tinta, mm(espessura) if espessura > 0 else 1.0)
        caneta.setCosmetic(espessura <= 0)
        if estilo in PADROES_BORDA:
            caneta.setDashPattern(PADROES_BORDA[estilo])
        return caneta

    @staticmethod
    def _caminho_nuvem(caminho: QPainterPath, p0, p1, arco: float) -> None:
        """Nuvem de revisão no formato do BricsCAD (Eng. Rodrigo, 20/12/2026): arcos para dentro do retângulo dos
        dois cantos, no sentido horário, cada um grosso no começo e fino no fim; o caminho é o contorno preenchido."""
        from estructo.desenho.nuvem_revisao import contornos_caligrafia
        caminho.setFillRule(Qt.FillRule.WindingFill)
        for poligono in contornos_caligrafia(p0, p1, arco):
            caminho.addPolygon(QPolygonF([QPointF(x, y) for x, y in poligono]))
            caminho.closeSubpath()

    @staticmethod
    def _forma_tag(caminho: QPainterPath, centro, meia_l: float, meia_a: float, forma: str):
        """Desenha a forma da tag e devolve o teste "ponto dentro" (para cortar a linha de chamada na borda)."""
        cx, cy = centro
        if forma == "Círculo":
            r = math.hypot(meia_l, meia_a) if meia_l > meia_a * 1.2 else max(meia_l, meia_a)
            caminho.addEllipse(QPointF(cx, cy), r, r)
            return lambda p: math.dist(p, centro) <= r
        if forma == "Slot":
            r = meia_a
            a = max(0.0, meia_l)                          # semicírculos nas pontas, além do texto
            caminho.addRoundedRect(QRectF(cx - a - r, cy - r, 2 * (a + r), 2 * r), r, r)

            def dentro(p):
                dx = max(abs(p[0] - cx) - a, 0.0)
                return math.hypot(dx, p[1] - cy) <= r
            return dentro
        caminho.addRect(QRectF(cx - meia_l, cy - meia_a, 2 * meia_l, 2 * meia_a))
        return lambda p: abs(p[0] - cx) <= meia_l and abs(p[1] - cy) <= meia_a

    @staticmethod
    def _borda_da_forma(dentro, centro, alvo):
        """Ponto da borda da forma no segmento centro → alvo (bissecção); o alvo dentro da forma: o próprio centro."""
        if dentro(alvo):
            return centro
        lo, hi = 0.0, 1.0
        for _ in range(40):
            m = (lo + hi) / 2
            p = (centro[0] + (alvo[0] - centro[0]) * m, centro[1] + (alvo[1] - centro[1]) * m)
            lo, hi = (m, hi) if dentro(p) else (lo, m)
        return (centro[0] + (alvo[0] - centro[0]) * hi, centro[1] + (alvo[1] - centro[1]) * hi)

    def _ponta_chamada(self, raiz, itens, caminho, ponta, origem, terminacao, cor, tamanho=0.0):
        """Símbolo na ponta da chamada (seta cheia, seta vazada, círculo ou ponto); devolve onde a linha termina."""
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731
        comp = math.dist(ponta, origem)
        if comp <= 1e-12:
            return ponta
        ux, uy = (ponta[0] - origem[0]) / comp, (ponta[1] - origem[1]) / comp
        px, py = ponta
        cheio = QPainterPath()
        fim = ponta
        if terminacao in ("Seta cheia", "Seta vazada"):
            c, w = mm(CHAMADA_MM["seta_comprimento"]), mm(CHAMADA_MM["seta_largura"]) / 2
            if tamanho > 0:                               # DT.2c: seta própria (típicos), na mesma proporção
                c, w = mm(tamanho), mm(tamanho * CHAMADA_MM["seta_largura"] / CHAMADA_MM["seta_comprimento"]) / 2
            base = (px - ux * c, py - uy * c)
            alvo = cheio if terminacao == "Seta cheia" else caminho
            alvo.moveTo(px, py)
            alvo.lineTo(base[0] - uy * w, base[1] + ux * w)
            alvo.lineTo(base[0] + uy * w, base[1] - ux * w)
            alvo.closeSubpath()
            fim = base if c < comp else ponta
        elif terminacao == "Seta aberta":                 # DT.2c: as duas abas em V; a linha chega à ponta
            c, w = mm(CHAMADA_MM["seta_comprimento"]), mm(CHAMADA_MM["seta_largura"]) / 2
            if tamanho > 0:                               # DT.2c: seta própria (típicos), na mesma proporção
                c, w = mm(tamanho), mm(tamanho * CHAMADA_MM["seta_largura"] / CHAMADA_MM["seta_comprimento"]) / 2
            base = (px - ux * c, py - uy * c)
            caminho.moveTo(base[0] - uy * w, base[1] + ux * w)
            caminho.lineTo(px, py)
            caminho.lineTo(base[0] + uy * w, base[1] - ux * w)
        elif terminacao == "Sem ponta":
            pass
        elif terminacao == "Círculo":
            r = mm(CHAMADA_MM["circulo"])
            caminho.addEllipse(QPointF(px, py), r, r)
            fim = (px - ux * r, py - uy * r) if r < comp else ponta
        else:                                             # Ponto
            r = mm(CHAMADA_MM["ponto"])
            cheio.addEllipse(QPointF(px, py), r, r)
        if not cheio.isEmpty():
            item = QGraphicsPathItem(cheio, raiz)
            item.setPen(Qt.PenStyle.NoPen)
            item.setBrush(cor)
            item.setData(5, "cheio")
            itens.append(item)
        return fim

    def partes_da_metalica(self, d):
        """As partes (`simbolos_metalica.Partes`) da solda e da marca; a vista do documento acrescenta a cota de fabricação."""
        if d.tipo not in ("Solda", "Marca"):
            return None
        from estructo.desenho import simbolos_metalica as sm
        return sm.partes(d, pl.altura_no_modelo(1.0, self.escala_vista))

    @staticmethod
    def _desenhar_partes(partes, raiz, itens, cor, texto_simples) -> None:
        caminho, cheio = QPainterPath(), QPainterPath()
        for destino, linhas in ((caminho, partes.linhas), (cheio, partes.cheios)):
            for pts in linhas:
                destino.moveTo(*pts[0])
                for q in pts[1:]:
                    destino.lineTo(*q)
                if destino is cheio:
                    destino.closeSubpath()
        for (x, y), r in partes.circulos:
            caminho.addEllipse(QPointF(x, y), r, r)
        raiz.setPath(caminho)
        if not cheio.isEmpty():
            item = QGraphicsPathItem(cheio, raiz)
            item.setPen(Qt.PenStyle.NoPen)
            item.setBrush(cor)
            item.setData(5, "cheio")
            itens.append(item)
        for conteudo, ponto, altura, alinhar, angulo in partes.textos:
            t = texto_simples(conteudo, ponto, altura, math.degrees(angulo),
                              {"esquerda": "baixo-esquerda", "direita": "baixo-direita"}.get(alinhar, "centro-baixo"))
            t.setData(7, cor.name())                # a cor do texto fora da seleção

    def desenhar_anotacao(self, d, cor_padrao: QColor, mapa: dict | None = None) -> tuple[str, list]:
        """Desenha uma anotação (texto, nível, inclinação, nota, título, hachura, nuvem, chamada, tag ou cota) na
        cena e devolve (dono, itens). O dono é o ID que a seleção escolhe (a parte de um detalhe típico leva o do
        detalhe). `mapa`: vértices para resolver as cotas paramétricas (vazio no documento solto)."""
        from estructo.desenho.cotas import TIPOS_COTA
        mm = lambda v: pl.altura_no_modelo(v, self.escala_vista)     # noqa: E731 (mm de papel)
        mapa = mapa or {}
        dono = getattr(d, "_dono", d.id)                         # J.20: parte de um detalhe típico
        familia, negrito_da_fonte = fonte_na_tela(getattr(d, "fonte", FONTE_PADRAO))   # 20h19: SHX → TrueType
        fonte = QFont(familia)                                   # estilo Standard (pedido de 23h08)
        fonte.setStyleHint(QFont.StyleHint.SansSerif)
        fonte.setPointSizeF(10.0)
        fonte.setBold(bool(getattr(d, "negrito", False)) or negrito_da_fonte)   # pedido de 10/11/2026 04h59
        fonte.setItalic(bool(getattr(d, "italico", False)))
        raiz = QGraphicsPathItem()
        raiz.setData(4, dono)                                    # o clique escolhe o desenho (_ident_do_item)
        raiz.setData(1, "desenho")
        cor = QColor(d.cor) if getattr(d, "cor", "") else cor_padrao   # pedido de 11/11/2026 09h20
        if getattr(d, "cor", ""):
            raiz.setData(6, d.cor)                               # a seleção volta para esta cor
        raiz.setZValue(self.z_anotacao)
        caneta = QPen(cor, 1.0)
        caneta.setCosmetic(True)
        raiz.setPen(caneta)
        itens = [raiz]

        def texto_simples(conteudo, ponto, altura, angulo_graus=0.0, ancora="baixo-esquerda"):
            t = TextoCad(conteudo, raiz)
            t.setFont(fonte)
            t.setBrush(cor)
            bw, bh = t.boundingRect().width(), t.boundingRect().height()
            # âncora de baixo = a linha de base, como no DXF e no PDF (pedido do Eng. Rodrigo, 23/11/2026: na tela o
            # texto subia a descendente da fonte e o de baixo da faixa encostava na linha)
            base = t.linha_de_base() if self.texto_pela_base and hasattr(t, "linha_de_base") else bh
            dx = {"baixo-esquerda": 0.0, "centro-baixo": -bw / 2, "centro-cima": -bw / 2, "meio-esquerda": 0.0,
                  "cima-esquerda": 0.0, "centro": -bw / 2, "meio-direita": -bw, "baixo-direita": -bw}
            dy = {"baixo-esquerda": -base, "centro-baixo": -base, "centro-cima": 0.0, "meio-esquerda": -bh / 2,
                  "cima-esquerda": 0.0, "centro": -bh / 2, "meio-direita": -bh / 2, "baixo-direita": -base}
            t.setTransform(QTransform().rotate(-angulo_graus).translate(dx[ancora], dy[ancora]))
            self._anotacao(t, altura, t.font())
            t.setPos(*ponto)
            itens.append(t)
            return t

        proprias = self.partes_da_metalica(d)       # MET.30: solda, marca e cota de fabricação, com o mesmo traço do DXF
        if proprias is not None:
            self._desenhar_partes(proprias, raiz, itens, cor, texto_simples)
            self.cena.addItem(raiz)
            return dono, itens
        if d.tipo in TIPOS_COTA:                    # 11/11/2026: cotas (paramétricas resolvidas no modelo)
            self._desenhar_cota(d, mapa, raiz, itens, fonte)
            self.cena.addItem(raiz)
            return dono, itens
        x, y = d.pontos[0]
        caminho = QPainterPath()
        if d.tipo == "Texto":
            texto_simples(self.texto_exibido(d), (x, y), d.altura_texto, math.degrees(d.angulo))
        elif d.tipo == "Nível" and d.estilo == "vista":
            # como o símbolo de nível dos cortes (bloco DXF do Eng. Rodrigo): triângulo com a ponta no nível,
            # haste, linha de chamada e o texto em cima
            sm = SIMBOLO_NIVEL_MM
            topo = y + mm(sm["triangulo"])
            chamada = topo + mm(sm["haste"])
            caminho.moveTo(x, y)
            caminho.lineTo(x + mm(sm["triangulo"] / 2), topo)
            caminho.lineTo(x - mm(sm["triangulo"] / 2), topo)
            caminho.closeSubpath()
            caminho.moveTo(x, topo)
            caminho.lineTo(x, chamada)
            caminho.lineTo(x + mm(sm["chamada"]), chamada)
            texto_simples(self.texto_do_nivel(d), (x, chamada + mm(sm["folga_texto"])), sm["texto"])
        elif d.tipo == "Nível":
            # nível em planta: círculo com dois quadrantes cheios e o texto à direita
            r = mm(SIMBOLO_NIVEL_PLANTA_MM["raio"])
            caminho.addEllipse(QPointF(x, y), r, r)
            caminho.moveTo(x - r, y)
            caminho.lineTo(x + r, y)
            caminho.moveTo(x, y - r)
            caminho.lineTo(x, y + r)
            cheio = QPainterPath()
            for a0 in (0.0, 180.0):
                cheio.moveTo(x, y)
                cheio.arcTo(QRectF(x - r, y - r, 2 * r, 2 * r), a0, 90.0)
                cheio.closeSubpath()
            quadrantes = QGraphicsPathItem(cheio, raiz)
            quadrantes.setPen(Qt.PenStyle.NoPen)
            quadrantes.setBrush(cor)
            quadrantes.setData(5, "cheio")
            itens.append(quadrantes)
            if len(d.pontos) >= 2 and math.dist(d.pontos[0], d.pontos[1]) > r:
                # pedido de 11/11/2026 09h16: o texto arrastado pelo grip puxa uma linha de chamada do símbolo
                # até o começo de um traço horizontal sob o texto
                bx, by = d.pontos[1]
                lado = 1.0 if bx >= x else -1.0
                folga = mm(SIMBOLO_NIVEL_PLANTA_MM["folga"])
                t = texto_simples(self.texto_do_nivel(d), (bx + lado * folga, by + folga / 2),
                                  SIMBOLO_NIVEL_PLANTA_MM["texto"],
                                  ancora="baixo-esquerda" if lado > 0 else "baixo-direita")
                largura = t.mapRectToParent(t.boundingRect()).width()
                dist = math.hypot(bx - x, by - y)
                caminho.moveTo(x + (bx - x) / dist * r, y + (by - y) / dist * r)
                caminho.lineTo(bx, by)
                caminho.lineTo(bx + lado * (largura + 2 * folga), by)
            else:
                texto_simples(self.texto_do_nivel(d), (x + r + mm(SIMBOLO_NIVEL_PLANTA_MM["folga"]), y),
                              SIMBOLO_NIVEL_PLANTA_MM["texto"], ancora="meio-esquerda")
        elif d.tipo == "Inclinação" and len(d.pontos) == 2:
            (ax, ay), (bx, by) = d.pontos
            comp = math.hypot(bx - ax, by - ay)
            if comp > 1e-9:
                ux, uy = (bx - ax) / comp, (by - ay) / comp
                s_ = SETA_INCLINACAO_MM
                caminho.moveTo(ax, ay)
                caminho.lineTo(bx, by)
                ponta = QPainterPath()                        # cabeça cheia na ponta final (sentido da descida)
                base = (bx - ux * mm(s_["comprimento"]), by - uy * mm(s_["comprimento"]))
                w = mm(s_["largura"]) / 2
                ponta.moveTo(bx, by)
                ponta.lineTo(base[0] - uy * w, base[1] + ux * w)
                ponta.lineTo(base[0] + uy * w, base[1] - ux * w)
                ponta.closeSubpath()
                cabeca = QGraphicsPathItem(ponta, raiz)
                cabeca.setPen(Qt.PenStyle.NoPen)
                cabeca.setBrush(cor)
                cabeca.setData(5, "cheio")
                itens.append(cabeca)
                ang = math.degrees(math.atan2(uy, ux))
                if ang > 90.0 + 1e-9 or ang <= -90.0 + 1e-9:  # texto sempre legível (da esquerda para a direita)
                    ang -= 180.0 if ang > 0 else -180.0
                na = math.radians(ang + 90.0)                 # normal "para cima" do texto
                meio = ((ax + bx) / 2, (ay + by) / 2)
                folga = mm(s_["folga_texto"])
                cima = (meio[0] + math.cos(na) * folga, meio[1] + math.sin(na) * folga)
                baixo = (meio[0] - math.cos(na) * folga, meio[1] - math.sin(na) * folga)
                if d.texto:
                    texto_simples(d.texto, cima, d.altura_texto, ang, "centro-baixo")
                texto_simples(self.texto_inclinacao(d.inclinacao), baixo, d.altura_texto, ang, "centro-cima")
        elif d.tipo == "Nota":
            t = QGraphicsTextItem(raiz)
            t.setFont(fonte)
            t.setPlainText(d.texto)
            t.setDefaultTextColor(QColor(TEXTO_NOTA))
            k = mm(d.altura_texto) / QFontMetricsF(fonte).capHeight()
            t.setTextWidth(mm(d.largura) / k)
            # margem do texto à caixa (pedido de 10/11/2026 04h59): o QTextDocument já põe 4 px de margem interna;
            # ela sai para valer só a margem pedida
            t.document().setDocumentMargin(0.0)
            t.setTextWidth(mm(d.largura) / k)
            margem = getattr(d, "margem", FOLGA_NOTA_MM)
            folga = (mm(margem) if margem > 0 else 0.0) / k
            r = t.boundingRect().adjusted(-folga, -folga, folga, folga)
            fundo = QGraphicsRectItem(r, t)
            fundo.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent)
            fundo_cor = QColor(d.cor_fundo)
            fundo_cor.setAlphaF(max(0.0, min(1.0, d.opacidade)))
            fundo.setBrush(fundo_cor)
            fundo.setPen(self._caneta_borda(cor, getattr(d, "borda", "Contínua"),
                                            mm(getattr(d, "espessura_borda", 0.25)) / k))
            fundo.setData(1, "fundo_nota")
            t.setTransform(QTransform().rotate(-math.degrees(d.angulo)).translate(folga, -r.bottom())
                           * QTransform.fromScale(k, -k))
            t.setPos(x, y)                                     # o ponto é o canto de baixo à esquerda da caixa
            itens += [t, fundo]
        elif d.tipo == "Título":
            # pedido de 10/11/2026 04h59: o título (8 mm) e, logo abaixo, a escala da vista (4 mm), que muda com ela
            titulo = texto_simples(self.texto_exibido(d), (x, y), d.altura_texto, ancora="baixo-esquerda")
            titulo.setData(5, "titulo_planta")
            # pedido de 11/11/2026 18h30: a escala é sempre a metade do título (8 mm → 4 mm), nunca maior que ele
            escala = texto_simples(self.texto_escala_titulo(), (x, y - mm(TITULO_PLANTA_MM["entrelinha"])),
                                   d.altura_texto * ALTURA_ESCALA_MM / ALTURA_TITULO_MM, ancora="cima-esquerda")
            escala.setData(5, "escala_planta")
        elif d.tipo == "Hachura" and len(d.pontos) >= 3:
            # pedido de 11/11/2026 19h27: polígono fechado com o padrão, a cor e a transparência da hachura
            caminho.moveTo(*d.pontos[0])
            for q in d.pontos[1:]:
                caminho.lineTo(*q)
            caminho.closeSubpath()
            tinta = QColor(cor)
            tinta.setAlphaF(max(0.0, min(1.0, float(d.opacidade))))
            # 22/11/2026 20h49: as linhas do padrão do CAD (as mesmas do DXF), na escala da vista; sólida ou padrão
            # denso demais para a escala: o pincel do Qt, como antes
            linhas = ph.segmentos(d.pontos, d.padrao_hachura, self.escala_vista, getattr(d, "escala_hachura", 1.0),
                                  getattr(d, "angulo_hachura", 0.0))
            if linhas:
                padrao = QPainterPath()
                for a, b in linhas:
                    padrao.moveTo(*a)
                    padrao.lineTo(*b)
                tracos = QGraphicsPathItem(padrao, raiz)
                caneta_padrao = QPen(tinta, 1.0)
                caneta_padrao.setCosmetic(True)
                tracos.setPen(caneta_padrao)
                tracos.setData(1, "padrao_hachura")
                tracos.setData(5, "hachura")
                raiz.setBrush(Qt.BrushStyle.NoBrush)
            else:
                raiz.setBrush(QBrush(tinta, ESTILOS_HACHURA.get(d.padrao_hachura, Qt.BrushStyle.SolidPattern)))
            borda = self._caneta_da_borda_da_hachura(d, cor, mm)        # 22/11/2026 21h04
            raiz.setPen(borda)
            raiz.setData(6, borda.color().name().upper())   # a seleção volta para a cor da borda
            if getattr(d, "fundo_hachura", ""):        # 22/11/2026 21h03: fundo sólido com cor e transparência próprias
                fundo_cor = QColor(d.fundo_hachura)
                fundo_cor.setAlphaF(max(0.0, min(1.0, float(getattr(d, "opacidade_fundo", 1.0)))))
                fundo = QGraphicsPathItem(caminho, raiz)
                fundo.setPen(Qt.PenStyle.NoPen)
                fundo.setBrush(fundo_cor)
                fundo.setFlag(QGraphicsItem.GraphicsItemFlag.ItemStacksBehindParent)
                fundo.setData(1, "fundo_hachura")
                fundo.setData(5, "hachura")
            raiz.setZValue(self.z_hachura)           # por baixo das vigas, pilares e textos
            raiz.setData(5, "hachura")
        elif d.tipo == "Nuvem" and len(d.pontos) == 2:
            # pedido de 10/11/2026 05h00: retângulo de arcos com o número da revisão em vermelho no meio
            self._caminho_nuvem(caminho, d.pontos[0], d.pontos[1], mm(NUVEM_MM["arco"]))
            raiz.setPen(QPen(cor, mm(d.espessura_borda)))     # espessura impressa (mm de papel): a ponta fina
            raiz.setBrush(cor)                                 # a caligrafia é o contorno preenchido
            raiz.setData(5, "cheio")                           # a seleção pinta o preenchimento também
            if d.texto:
                cx, cy = (d.pontos[0][0] + d.pontos[1][0]) / 2, (d.pontos[0][1] + d.pontos[1][1]) / 2
                numero = texto_simples(d.texto, (cx, cy), d.altura_texto, ancora="centro")
                numero.setBrush(QColor(CORES.vermelho))
                numero.setData(7, CORES.vermelho)          # cor fixa fora da seleção
        elif (d.tipo == "Tag" and len(d.pontos) == 2) or (d.tipo == "Chamada" and len(d.pontos) >= 2):
            (ax, ay), (bx, by) = d.pontos[0], d.pontos[-1]
            dobras = [tuple(q) for q in d.pontos[1:-1]]      # DT.2c: chamada em L ou inclinada, como no original
            if math.dist((ax, ay), (bx, by)) > 1e-9:
                if d.tipo == "Chamada":
                    # pedido de 05h00: texto de uma ou várias linhas com patamar horizontal no fim da chamada
                    lado = 1.0 if bx >= (dobras[-1][0] if dobras else ax) else -1.0
                    if getattr(d, "alinhamento", "") or getattr(d, "ligacao", ""):
                        # DT.2c: alinhamento e ligação próprios (detalhes típicos): cada linha onde o DXF a põe
                        from estructo.desenho.dxf_documento import geometria_da_chamada
                        (_q, fim), linhas_ = geometria_da_chamada(d, mm(1.0))
                        for texto_, ponto_, alinhar_ in linhas_:
                            texto_simples(texto_, ponto_, d.altura_texto, ancora={
                                "esquerda": "baixo-esquerda", "direita": "baixo-direita"}.get(alinhar_, "centro-baixo"))
                    else:
                        fim = (bx + lado * mm(CHAMADA_MM["patamar"]), by)
                        ponto_texto = (fim[0] + lado * mm(CHAMADA_MM["folga"]), by)
                        t_cham = texto_simples(d.texto, ponto_texto, d.altura_texto,
                                               ancora="meio-esquerda" if lado > 0 else "meio-direita")
                        if d.estilo == "ferro":            # tag do ferro (23/11/2026): a 2ª linha centrada na 1ª
                            t_cham.centrar_linhas = True
                    inicio_linha = (bx, by)
                    caminho.moveTo(*fim)
                    caminho.lineTo(bx, by)
                else:
                    # pedido de 05h01: tag com círculo, slot ou retângulo em volta do texto
                    t = texto_simples(d.texto, (bx, by), d.altura_texto, ancora="centro")
                    caixa = t.sceneBoundingRect() if t.scene() else t.mapRectToParent(t.boundingRect())
                    m = mm(d.margem) if d.margem > 0 else 0.0
                    contorno = QPainterPath()
                    dentro = self._forma_tag(contorno, (bx, by), caixa.width() / 2 + m, caixa.height() / 2 + m,
                                             d.forma_tag)
                    figura = QGraphicsPathItem(contorno, raiz)        # a forma com o estilo de borda escolhido
                    figura.setPen(self._caneta_borda(cor, d.borda, mm(d.espessura_borda)))
                    figura.setData(5, "forma_tag")
                    itens.append(figura)
                    inicio_linha = self._borda_da_forma(dentro, (bx, by), (ax, ay))
                if d.tipo == "Chamada" and dobras:
                    fim_linha = self._ponta_chamada(raiz, itens, caminho, (ax, ay), dobras[0], d.terminacao, cor,
                                                    getattr(d, "tamanho_seta", 0.0))
                    caminho.moveTo(*inicio_linha)
                    for q in reversed(dobras):
                        caminho.lineTo(*q)
                    caminho.lineTo(*fim_linha)
                else:
                    fim_linha = self._ponta_chamada(raiz, itens, caminho, (ax, ay), inicio_linha, d.terminacao, cor,
                                                    getattr(d, "tamanho_seta", 0.0) if d.tipo == "Chamada" else 0.0)
                    caminho.moveTo(*inicio_linha)
                    caminho.lineTo(*fim_linha)
        raiz.setPath(caminho)
        self.cena.addItem(raiz)
        return dono, itens
