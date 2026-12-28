"""VN.1: figura viva da calculadora de vento: o corte com as pressões do caso escolhido e a planta com as zonas e os coeficientes.

Só desenha a entrada e o resultado de `estructo.cargas.calculadora_vento`. Seta para dentro da superfície é pressão; para fora, sucção."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPen, QPolygonF

from estructo.cargas import calculadora_vento as cv
from estructo.cargas import vento_outras_formas as vo
from estructo_ui.janelas.croqui_calculadora import Croqui

PRESSAO, SUCCAO = "#C0392B", "#1F6FB2"
SETA_MAX = 46.0                            # px do maior coeficiente da figura


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _c(v: float) -> str:
    return "0,00" if abs(v) < 0.005 else f"{v:+.2f}".replace(".", ",").replace("-", "−")


def perfil(d: cv.DadosVento) -> list[tuple[float, float]]:
    """A linha do telhado no corte, da esquerda para a direita (m)."""
    h, topo, b = d.altura, d.altura_do_telhado, d.largura
    if d.tipo in (cv.DUAS_AGUAS, cv.ISOLADA_DUAS):
        return [(0.0, h), (b / 2, topo), (b, h)]
    if d.tipo == cv.CALHA:
        return [(0.0, h), (b / 2, h - b / 2 * d.tg), (b, h)]
    if d.tipo == cv.ARCO:
        return [(y, h + z) for y, z in vo.divisas_do_arco(b, d.flecha)]
    if d.tipo == cv.ISOLADA_CALHA:
        return [(0.0, topo), (b / 2, h), (b, topo)]
    if d.tipo in (cv.UMA_AGUA, cv.ISOLADA_UMA, cv.MARQUISE):          # as metades alta e baixa têm coeficientes próprios
        return [(0.0, topo), (b / 2, (h + topo) / 2), (b, h)]
    pontos = [(0.0, h)]
    divisas = cv.divisas(d)
    for i, y in enumerate(divisas[1:]):
        pontos.append((y, topo if i % 2 == 0 else h))
    return pontos


class CroquiVento(Croqui):
    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiVento")
        self.setMinimumHeight(320)
        self.dados: cv.DadosVento | None = None
        self.incidencia: cv.Incidencia | None = None
        self.cpi = 0.0

    def definir(self, dados, incidencia=None, cpi: float = 0.0) -> None:
        self.dados, self.incidencia, self.cpi = dados, incidencia, cpi
        self.update()

    def caixa(self) -> QRectF | None:
        d = self.dados
        if d is None or min(d.comprimento, d.largura, d.altura, d.altura_total) <= 0.0:
            return None
        curva = d.tipo in (cv.ARCO, cv.CUPULA) or d.altura_da_cobertura == d.flecha and d.tipo == cv.CILINDRO and d.cobertura == cv.TOPO_CUPULA
        if curva and d.flecha < d.largura / 1000:
            return None
        return QRectF(0.0, 0.0, 1.0, 1.0)              # cada metade tem o seu enquadramento

    def _enquadrar(self, r: QRectF, larg: float, alt: float) -> None:
        self.esc = min(r.width() / larg, r.height() / alt)
        self._origem = (r.center().x() - self.esc * larg / 2, r.center().y() + self.esc * alt / 2)

    def desenhar(self, p) -> None:
        d = self.dados
        if d.tipo in cv.REDONDAS or d.tipo == cv.CORPO:
            from estructo_ui.janelas.croqui_vento_redondo import desenhar
            desenhar(self, p)
            return
        if d.tipo in cv.ABERTAS:
            from estructo_ui.janelas.croqui_vento_aberto import desenhar
            desenhar(self, p)
            return
        alto = self.height() - 40.0
        if d.tipo == cv.MURO:
            self._muro(p, QRectF(70, 60, self.width() - 140, alto - 100))
            return
        meio = self.width() * 0.52
        self._titulo(p, 0, meio, f"Corte, visto da frente · {'livre' if d.tipo in cv.ISOLADAS else 'beiral'} {_n(d.altura)} m · topo {_n(d.altura_total)} m")
        self._titulo(p, meio, self.width(), "Planta")
        self._enquadrar(QRectF(98, 100, meio - 188, alto - 152), d.largura_total, d.altura_total * (1.25 if d.tipo == cv.MARQUISE else 1.0))
        self._corte(p)
        self._enquadrar(QRectF(meio + 74, 90, self.width() - meio - 140, alto - 152), d.comprimento, d.largura_total)
        self._planta(p)

    def rodape(self):
        if self.incidencia is None:
            return []
        if self.dados.tipo == cv.MURO:
            return [(f"{self.incidencia.nome}. F: resultante do vento na face do muro.", "texto_secundario")]
        if self.dados.tipo == cv.CORPO:
            return [("Coeficiente de arrasto da Tabela 14 para a seção escolhida.", "texto_secundario")]
        if self.dados.tipo in cv.ABERTAS:
            como = "Barras de contraventamento só indicadas; vale o índice de área exposta. " if self.dados.tipo != cv.BARRA else ""
            return [(f"{self.incidencia.nome}. {como}Vermelho: forças do vento.", "texto_secundario")]
        if self.dados.tipo in cv.REDONDAS:
            return [(f"Coeficientes (cpe − cpi), cpi {_c(self.cpi)}. Vermelho: pressão. Azul: sucção.", "texto_secundario")]
        o_que = ("Coeficientes das duas faces somadas. Vermelho: para baixo. Azul: para cima." if self.dados.tipo in cv.ISOLADAS else
                 "Coeficientes (Ce − cpi) no corte e Ce na planta. Vermelho: pressão. Azul: sucção.")
        cpi = "" if self.dados.tipo in cv.ISOLADAS else f", cpi {_c(self.cpi)}"
        return [(f"{self.incidencia.nome}{cpi}. {o_que}", "texto_secundario")]

    def _titulo(self, p, x0: float, x1: float, texto: str) -> None:
        p.setPen(self.cor("texto_secundario"))
        p.drawText(QRectF(x0, 6, x1 - x0, 18), Qt.AlignmentFlag.AlignCenter, texto)

    # --- setas -------------------------------------------------------------------------------------------------------
    def _seta(self, p, de: QPointF, ate: QPointF, cor: QColor, grossa: float = 1.4) -> None:
        dx, dy = ate.x() - de.x(), ate.y() - de.y()
        n = math.hypot(dx, dy)
        if n < 1.0:
            return
        ux, uy = dx / n, dy / n
        k = min(7.0, n * 0.6)
        p.setPen(QPen(cor, grossa))
        p.drawLine(de, ate - QPointF(ux * k * 0.7, uy * k * 0.7))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(cor))
        base = ate - QPointF(ux * k, uy * k)
        p.drawPolygon(QPolygonF([ate, base + QPointF(-uy * k * 0.45, ux * k * 0.45), base + QPointF(uy * k * 0.45, -ux * k * 0.45)]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _rotulo(self, p, centro: QPointF, texto: str, cor: QColor | None = None) -> None:
        larg = p.fontMetrics().horizontalAdvance(texto) + 6
        r = QRectF(centro.x() - larg / 2, centro.y() - 9, larg, 18)
        p.fillRect(r, self.cor("fundo_campo"))
        p.setPen(cor or self.cor("texto"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, texto)

    def _carga(self, p, a, b, c0: float, c1: float, fora: tuple[float, float], maior: float) -> None:
        """Diagrama do coeficiente entre os pontos `a` e `b` (mundo); `fora`: a normal que sai da superfície, na tela."""
        pa, pb = self.tela(*a), self.tela(*b)
        comp = math.hypot(pb.x() - pa.x(), pb.y() - pa.y())
        if comp < 2.0:
            return
        def ponta(t: float) -> tuple[QPointF, QPointF, float]:
            c = c0 + t * (c1 - c0)
            base = pa + (pb - pa) * t + QPointF(fora[0] * 3, fora[1] * 3)
            lado = abs(c) / maior * SETA_MAX
            return base, base + QPointF(fora[0] * lado, fora[1] * lado), c
        n = max(2, min(12, round(comp / 22)))
        cor = QColor(PRESSAO if c0 + c1 > 0 else SUCCAO)
        fundo = QColor(cor)
        fundo.setAlpha(28)
        b0, e0, _ = ponta(0.0)
        b1, e1, _ = ponta(1.0)
        p.setPen(QPen(cor, 1.0))
        p.setBrush(fundo)
        p.drawPolygon(QPolygonF([b0, e0, e1, b1]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(n + 1):
            base, fim, c = ponta(i / n)
            if c > 0:
                self._seta(p, fim, base, cor)
            else:
                self._seta(p, base, fim, cor)
        if self._rotulos and c0 == c1 and self._rotulos[-1][1] == _c(c0) and self.dados.tipo == cv.ARCO and fora[1] != 0.0:
            return                                             # partes vizinhas do arco com o mesmo valor
        if c0 == c1:
            _b, fim, _x = ponta(0.5)
            self._rotulos.append((fim + QPointF(fora[0] * 20, fora[1] * 13), _c(c0), cor))
        else:
            for t, c in ((0.0, c0), (1.0, c1)):
                self._rotulos.append((ponta(t)[1] + QPointF(fora[0] * 20, fora[1] * 13), _c(c), cor))

    # --- corte -------------------------------------------------------------------------------------------------------
    def _coeficientes(self):
        """(esquerda, direita, telhado) do corte: a zona mais carregada de cada superfície no vento ao longo da cumeeira."""
        inc = self.incidencia
        if inc is None or not inc.zonas:
            return None
        d = self.dados

        def da_face(face):
            z = [z for z in inc.zonas if z.face == face]
            return max(z, key=lambda z: abs(z.medio - self.cpi)).medio - self.cpi if z else None
        aguas = [z for z in inc.zonas if z.face == cv.TELHADO]
        n = len(perfil(d)) - 1
        if inc.angulo in (0, 180) and aguas:
            pior = max(aguas, key=lambda z: abs(z.medio - self.cpi)).medio - self.cpi
            telhado = [(pior, pior)] * n
        elif len(aguas) == 1:
            z = aguas[0]
            telhado = [(z.ce, z.ce if z.ce_fim is None else z.ce_fim)]
        else:
            telhado = [(z.ce - self.cpi, z.ce - self.cpi) for z in aguas]
        return da_face(cv.ESQUERDA), da_face(cv.DIREITA), telhado

    def _corte(self, p) -> None:
        d = self.dados
        linha = perfil(d)
        aberta = d.tipo in cv.ISOLADAS
        p.setPen(QPen(self.cor("texto_secundario"), 1))
        chao0, chao1 = self.tela(0, 0), self.tela(d.largura_total, 0)
        p.drawLine(chao0 - QPointF(30, 0), chao1 + QPointF(30, 0))
        curva = [(y, d.altura + z) for y, z in vo.divisas_do_arco(d.largura, d.flecha, 48)] if d.tipo == cv.ARCO else linha
        contorno = QPolygonF([self.tela(0, 0)] + [self.tela(*q) for q in curva] + [self.tela(d.largura_total, 0)])
        if not aberta:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.cor("bloco_concreto"))
            p.drawPolygon(contorno)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(self.cor("texto"), 2.0))
        if aberta:
            if d.tipo == cv.MARQUISE:
                x = d.largura if d.queda_para_o_edificio else 0.0
                topo, chao = self.tela(x, 1.25 * d.altura_total), self.tela(x, 0.0)
                predio = QRectF(topo, chao + QPointF(26 if x else -26, 0)).normalized()
                p.fillRect(predio, self.cor("bloco_concreto"))
                p.drawLine(topo, chao)
                p.setPen(self.cor("texto_secundario"))
                p.save()
                p.translate(predio.center())
                p.rotate(-90)
                p.drawText(QRectF(-60, -9, 120, 18), Qt.AlignmentFlag.AlignCenter, "Edifício")
                p.restore()
                p.setPen(QPen(self.cor("texto"), 2.0))
            for x in () if d.tipo == cv.MARQUISE else (0.04 * d.largura, 0.96 * d.largura):
                z = next(a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1]) for a, b in zip(linha, linha[1:]) if a[0] <= x <= b[0])
                p.drawLine(self.tela(x, 0), self.tela(x, z))
            p.drawPolyline(QPolygonF([self.tela(*q) for q in linha]))
            for (x, z), livre in ((linha[0], d.tipo != cv.MARQUISE or d.queda_para_o_edificio), (linha[-1], d.tipo != cv.MARQUISE or not d.queda_para_o_edificio)):
                if d.aba > 0 and livre:
                    p.drawLine(self.tela(x, z), self.tela(x, z + d.aba))
        else:
            p.drawPolyline(contorno)
            if d.tipo in cv.COM_PLATIBANDA and d.platibanda > 0:
                for x, z in (linha[0], linha[-1]):
                    p.drawLine(self.tela(x, z), self.tela(x, max(z, d.altura + d.platibanda)))
        self._rotulos: list = []
        coef = self._coeficientes()
        if coef is not None:
            esq, dir_, telhado = coef
            if len(telhado) == 1:                                       # um coeficiente que varia de uma borda à outra
                linha = [linha[0], linha[-1]]
            bordas = (0.0, 0.0)                                         # coeficientes nas platibandas do corte: a força vai com o vento
            if self.incidencia.angulo in (90, 270) and d.tipo in cv.COM_PLATIBANDA and d.platibanda > 0:
                bar, sot = cv.platibandas(self.incidencia.angulo, self.incidencia.zonas)
                bordas = (bar, -sot) if self.incidencia.angulo == 90 else (-sot, bar)
            maior = max([abs(v) for v in (*bordas, esq, dir_) if v is not None] + [abs(v) for par in telhado for v in par] + [0.1])
            for lado, x, fora in ((esq, 0.0, (-1.0, 0.0)), (dir_, d.largura_total, (1.0, 0.0))):
                if lado is not None:
                    self._carga(p, (x, 0.0), (x, linha[0][1] if x == 0.0 else linha[-1][1]) if d.tipo != cv.SERRA_VERTICAL else (x, d.altura), lado, lado, fora, maior)
            for c, (x, z), fora in zip(bordas, (linha[0], linha[-1]), ((-1.0, 0.0), (1.0, 0.0))):
                if c and d.altura + d.platibanda > z + 1e-6:
                    self._carga(p, (x, z), (x, d.altura + d.platibanda), c, c, fora, maior)
            for (a, b), (c0, c1) in zip(zip(linha, linha[1:]), telhado):
                pa, pb = self.tela(*a), self.tela(*b)
                dx, dy = pb.x() - pa.x(), pb.y() - pa.y()
                n = math.hypot(dx, dy) or 1.0
                self._carga(p, a, b, c0, c1, (dy / n, -dx / n), maior)
        for centro, texto, cor in self._rotulos:
            self._rotulo(p, centro, texto, cor)
        self.cota(p, (d.largura_total, 0), (0, 0), f"{_n(d.largura_total)} m", 20.0)
        if self.incidencia is not None and self.incidencia.angulo in (90, 270):
            y = 44.0
            de, ate = (QPointF(14, y), QPointF(62, y)) if self.incidencia.angulo == 90 else (QPointF(self.width() * 0.52 - 14, y), QPointF(self.width() * 0.52 - 62, y))
            self._seta(p, de, ate, self.cor("petroleo"), 3.0)
            p.setPen(self.cor("petroleo"))
            p.drawText(QRectF(min(de.x(), ate.x()) - 6, y - 24, 60, 16), Qt.AlignmentFlag.AlignCenter, "Vento")

    # --- planta ------------------------------------------------------------------------------------------------------
    def _planta(self, p) -> None:
        """x da planta para a direita, y para baixo: quem olha da frente para os fundos tem a lateral esquerda à esquerda."""
        d, inc = self.dados, self.incidencia
        cx, cy = d.comprimento, d.largura_total

        def em(x: float, y: float) -> QPointF:
            return self.tela(x, cy - y)
        fora = QRectF(em(0, 0), em(cx, cy))
        p.fillRect(fora, self.cor("bloco_concreto"))
        zonas = [] if inc is None else [z for z in inc.zonas if z.face == cv.TELHADO]
        for z in zonas:
            x0, x1, y0, y1 = z.caixa
            r = QRectF(em(x0, y0), em(x1, y1))
            cor = QColor(PRESSAO if z.medio > 0 else SUCCAO)
            cor.setAlpha(int(18 + 60 * min(abs(z.medio) / 1.5, 1.0)))
            p.fillRect(r, cor)
        p.setPen(QPen(self.cor("texto_secundario"), 1, Qt.PenStyle.DashLine))
        for z in zonas:
            x0, x1, y0, y1 = z.caixa
            p.drawRect(QRectF(em(x0, y0), em(x1, y1)))
        p.setPen(QPen(self.cor("texto"), 2.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(fora)
        for z in zonas:
            x0, x1, y0, y1 = z.caixa
            if z.ce_fim is None and self.esc * (y1 - y0) >= 15.0:        # a faixa estreita só tem o valor no corte e na tabela
                c = em((x0 + x1) / 2, (y0 + y1) / 2)
                p.setPen(self.cor("texto"))
                p.drawText(QRectF(c.x() - 40, c.y() - 9, 80, 18), Qt.AlignmentFlag.AlignCenter, _c(z.ce))
        for z in () if inc is None else inc.zonas:
            if z.face == cv.TELHADO:
                continue
            x0, x1, y0, y1 = z.caixa
            a, b = em(x0, y0), em(x1, y1)
            nx, ny = {cv.FRENTE: (-1, 0), cv.FUNDOS: (1, 0), cv.ESQUERDA: (0, -1), cv.DIREITA: (0, 1)}[z.face]
            cor = QColor(PRESSAO if z.ce > 0 else SUCCAO)
            p.setPen(QPen(cor, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            corte = QPointF(2, 0) if nx == 0 else QPointF(0, 2)
            deslocado = QPointF(nx * 5, ny * 5)
            ordem = 1 if (b.x() - a.x() if nx == 0 else b.y() - a.y()) >= 0 else -1
            p.drawLine(a + deslocado + corte * ordem, b + deslocado - corte * ordem)
            self._rotulo(p, (a + b) / 2 + QPointF(nx * 28, ny * 17), _c(z.ce), cor)
        if inc is not None and inc.angulo == 90:                       # a cota fica do lado oposto ao da seta do vento
            self.cota(p, (cx, 0), (0, 0), f"{_n(cx)} m", 32.0)
        else:
            self.cota(p, (0, cy), (cx, cy), f"{_n(cx)} m", 32.0)
        if inc is None:
            return
        cor, meio = self.cor("petroleo"), fora.center()
        # do lado de onde o vento vem, além dos coeficientes da parede
        pontas = {0: (QPointF(fora.left() - 66, meio.y() - 26), QPointF(fora.left() - 22, meio.y() - 26)),
                  45: (QPointF(fora.left() - 58, fora.top() - 46), QPointF(fora.left() - 24, fora.top() - 16)),
                  135: (QPointF(fora.right() + 58, fora.top() - 46), QPointF(fora.right() + 24, fora.top() - 16)),
                  225: (QPointF(fora.right() + 58, fora.bottom() + 46), QPointF(fora.right() + 24, fora.bottom() + 16)),
                  315: (QPointF(fora.left() - 58, fora.bottom() + 46), QPointF(fora.left() - 24, fora.bottom() + 16)),
                  180: (QPointF(fora.right() + 62, meio.y() - 26), QPointF(fora.right() + 18, meio.y() - 26)),
                  270: (QPointF(fora.right() - 14, fora.bottom() + 54), QPointF(fora.right() - 14, fora.bottom() + 14)),
                  90: (QPointF(fora.right() - 14, fora.top() - 44), QPointF(fora.right() - 14, fora.top() - 10))}
        de, ate = pontas[int(inc.angulo)]
        self._seta(p, de, ate, cor, 3.0)

    # --- muro --------------------------------------------------------------------------------------------------------
    def _muro(self, p, r: QRectF) -> None:
        d, inc = self.dados, self.incidencia
        self._titulo(p, 0, self.width(), "Vista do muro")
        self._enquadrar(r, d.comprimento, max(d.altura_total, 0.1))
        chao = self.tela(0, 0).y()
        p.setPen(QPen(self.cor("texto_secundario"), 1))
        p.drawLine(QPointF(r.left() - 30, chao), QPointF(r.right() + 30, chao))
        self.concreto(p, [(0, d.afastamento), (d.comprimento, d.afastamento), (d.comprimento, d.altura_total), (0, d.altura_total)], hachura=False)
        self.cota(p, (0, d.altura_total), (d.comprimento, d.altura_total), f"{_n(d.comprimento)} m", 22.0)
        self.cota(p, (0, d.afastamento), (0, d.altura_total), f"{_n(d.altura)} m", 22.0)
        if inc is not None:
            e = next(x for a, _cf, x in cv.muro_do(d) if a == inc.angulo)
            q = self.tela(e, d.afastamento + d.altura / 2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(PRESSAO))
            p.drawEllipse(q, 5, 5)
            p.setBrush(Qt.BrushStyle.NoBrush)
            self._rotulo(p, q + QPointF(0, 20), f"F, a {_n(e)} m da borda de barlavento", QColor(PRESSAO))
