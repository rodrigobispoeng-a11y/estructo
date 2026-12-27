"""MET.5: figuras da calculadora «Perfil metálico»: a seção cotada, com os raios de laminação, e a barra com as cargas e
os diagramas. Só desenham o catálogo, a entrada e o resultado do núcleo (`aco.barra_carregada`)."""
from __future__ import annotations

import itertools
import math
from dataclasses import replace

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QSizePolicy, QWidget

from estructo import unidades as un
from estructo.aco import barra_carregada as bc
from estructo.aco import dobrados as do
from estructo.aco import perfis_dobrados as pd
from estructo.aco import terca_continua as tc
from estructo.aco.materiais import E
from estructo.aco.secoes import SecaoAco, de_perfil
from estructo.modelo import perfis_metalicos as pf
from estructo_ui import tema
from estructo_ui.janelas.croqui_calculadora import Croqui, _f

ACO_CLARO = "#8FA8C4"                       # azul-aço, para não ler como concreto
LIMITE_ALERTA = 0.90


def cor_do_aproveitamento(v: float) -> str:
    """Token do tema: verde até 90 %, âmbar até 100 %, vermelho acima."""
    return "verde_ok" if v <= LIMITE_ALERTA else "ambar" if v <= 1.0 + 1e-6 else "vermelho"


def pecas(nome: str, afastamento: float = 0.0) -> list[tuple[list[tuple[float, float]], list[tuple[float, float]]]]:
    """(contorno, vazio) de cada peça, com o centro da caixa na origem: uma, os dois perfis do caixão ou as duas cantoneiras com a mesa em
    cima."""
    p = bc.catalogo().get(nome)
    s = bc.secao_da_barra(nome)
    if do.e_dobrada(s):
        return [(c, []) for c in do.contornos(s)]
    if p is None or p.forma != "2L":
        return [contornos(nome)]
    m, uma = afastamento / 2, pf.contorno(replace(p, forma="L", familia=pf.CANTONEIRA, b=p.b / 2))
    direita = [(x + p.b / 4000 + m, -y) for x, y in reversed(uma)]
    return [([(-x, y) for x, y in reversed(direita)], []), (direita, [])]


def contornos(nome: str) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Contorno e vazio (m) com a concordância entre alma e mesa e os cantos dos tubos."""
    s = bc.secao_da_barra(nome)
    if do.e_dobrada(s):
        return do.contorno(s), []
    p = pf.perfil(nome)
    return pf.contorno(p), pf.vazio(p)


class CroquiPerfil(Croqui):
    """A seção com as medidas em mm, os eixos e, no U, no Ue e na cartola, o centro de cisalhamento."""

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiPerfil")
        self.margem = 52.0
        self.margem_direita = 72.0
        self.perfil = ""
        self.solto: pf.Perfil | None = None              # BP.1: o perfil que ainda não está no catálogo
        self.inclinacao = 0.0
        self.dados = None
        self.resultado = None

    @property
    def secao(self) -> SecaoAco:
        if self.solto is not None:
            return de_perfil(self.solto)
        return bc.secao_da_barra(self.perfil, self.dados.afastamento if self.dados else 0.0)

    def definir(self, dados: bc.DadosBarra, resultado: bc.ResultadoBarra | None = None) -> None:
        self.dados, self.resultado = dados, resultado
        self.perfil, self.inclinacao = dados.perfil, dados.inclinacao
        self.update()

    def definir_perfil(self, p: pf.Perfil | None) -> None:
        self.solto, self.perfil, self.dados = p, p.nome if p is not None else "", None
        self.update()

    def pecas(self):
        if self.solto is not None:
            return [(c.contorno, c.vazio) for c in pf.contornos(self.solto)]
        return pecas(self.perfil, self.secao.folga)

    def caixa(self) -> QRectF | None:
        if not self.perfil:
            return None
        s = self.secao
        meia = max(x for c, _ in self.pecas() for x, _ in c) * 100
        esq = min(-meia, (s.x0 + s.xg) * 100 - meia) if s.x0 else -meia
        topo = max(s.h * 50, (s.y0 + s.yg) * 100 - s.h * 50) if s.forma == "Cartola" else s.h * 50
        return QRectF(esq, -s.h * 50, meia - esq, topo + s.h * 50)

    def desenhar(self, p: QPainter) -> None:
        s = self.secao
        caminho = QPainterPath()
        for c in (c for peca in self.pecas() for c in peca):
            if c:
                caminho.addPolygon(QPolygonF([self.tela(x * 100, y * 100) for x, y in c]))
                caminho.closeSubpath()
        p.setPen(QPen(self.cor("texto"), 1.5))
        p.setBrush(QBrush(QColor(ACO_CLARO)))
        p.drawPath(caminho)
        p.setBrush(Qt.BrushStyle.NoBrush)
        b, h = max(x for c, _ in self.pecas() for x, _ in c) * 100, s.h * 50                             # b: meia largura da caixa
        xg = s.xg * 100 - b if s.x0 else 0.0
        yg = s.yg * 100 - h if s.y0 else 0.0
        eixo = QPen(self.cor("petroleo"), 1, Qt.PenStyle.DashDotLine)
        folga = 14 / self.esc
        p.setPen(eixo)
        p.drawLine(self.tela(-b - folga, yg), self.tela(b + folga, yg))
        p.drawLine(self.tela(xg, -h - folga), self.tela(xg, h + folga))
        self.rotulo(p, self.tela(b + folga, yg) + QPointF(3, 0), "x", "petroleo")
        self.rotulo(p, self.tela(xg, h + folga) + QPointF(4, -4), "y", "petroleo")
        mm = lambda v: _f(v * 1000, 0 if abs(v * 1000 - round(v * 1000)) < 0.05 else 1)
        if s.forma == "TC":
            self.cota(p, (-b, -h), (b, -h), f"Ø {mm(s.h)} × {mm(s.tw)}", -30)
            return
        self.cota(p, (-b, -h), (-b, h), mm(s.h), 48 if s.x0 else 30)
        if do.e_dobrada(s):
            self._cotas_do_dobrado(p, s, b, h, mm)
            self._centro_de_torcao(p, s, xg, yg)
            return
        (bs, ts), (bi, ti) = s.mesas or ((s.b, s.tf), (s.b, s.tf))
        if s.mesas or s.forma == "T":                                               # a largura da mesa de cima, em cima
            self.cota(p, (-bs * 50, h), (bs * 50, h), mm(bs), 30)
        if s.forma != "T":
            self.cota(p, (-bi * 50, -h), (bi * 50, -h), mm(bi), -30)
        if s.forma == "2L":
            m, t = s.folga * 50, s.tf * 100
            self.chamada(p, self.tela(m + t / 2, -h * 0.5), QPointF(self.tela(b, 0).x() + 14, self.tela(0, -h * 0.5).y()), f"t {mm(s.tf)}")
            if s.folga:
                self.chamada(p, self.tela(0, -h * 0.8), QPointF(self.tela(b, 0).x() + 14, self.tela(0, -h * 0.8).y()), f"chapa {mm(s.folga)}")
            return
        if s.forma == "L":
            y = h * 0.45
            self.chamada(p, self.tela(-b + s.tw * 50, y), QPointF(self.tela(b, 0).x() + 14, self.tela(0, y).y()), f"t {mm(s.tw)}")
            self._centro_de_torcao(p, s, xg, yg)
            return
        self.chamada(p, self.tela(bs * 35, h - ts * 50), self.tela(b, h) + QPointF(14, -10), f"tf {mm(ts)}")
        if s.mesas:
            self.chamada(p, self.tela(bi * 35, -h + ti * 50), self.tela(b, -h) + QPointF(14, 10), f"tf {mm(ti)}")
        alma = {"U": -b + s.tw * 50, "TR": b - s.tw * 50}.get(s.forma, 0.0)
        self.chamada(p, self.tela(alma, h * 0.45), QPointF(self.tela(b, 0).x() + 14, self.tela(0, h * 0.45).y()), f"tw {mm(s.tw)}")
        self._centro_de_torcao(p, s, xg, yg)

    def _cotas_do_dobrado(self, p: QPainter, s: SecaoAco, b: float, h: float, mm) -> None:
        """Mesa, enrijecedor ou aba e espessura; no Z a mesa de baixo vai para o outro lado."""
        largura, borda = s.b * 100, s.enrijecedor * 100
        if s.forma == "Cartola":
            self.cota(p, (-largura / 2, h), (largura / 2, h), mm(s.b), 30)
            self.cota(p, (b - borda, -h), (b, -h), mm(s.enrijecedor), -30)
        else:
            self.cota(p, (b - largura, -h), (b, -h), mm(s.b), -30)
            if borda and s.forma in do.CAIXAS:                                      # o enrijecedor fica no meio
                self.cota(p, (b, h), (b, h - borda), f"D {mm(s.enrijecedor)}", 26)
            elif borda:
                self.cota(p, (b, -h), (b, -h + borda), mm(s.enrijecedor), -26)
        alma = {"Z": 0.0, "Ze": 0.0, "Cartola": largura / 2 - s.tw * 50, **dict.fromkeys(do.CAIXAS, b - s.tw * 50)}.get(s.forma, -b + s.tw * 50)
        y = h * 0.1
        self.chamada(p, self.tela(alma, y), QPointF(self.tela(b, 0).x() + 14, self.tela(0, y).y() - 16), f"t {_f(s.tw * 1000, 2)}")

    def _centro_de_torcao(self, p: QPainter, s: SecaoAco, xg: float, yg: float) -> None:
        if not (s.x0 or s.y0):
            return
        c = self.tela(xg + s.x0 * 100, yg + s.y0 * 100)
        p.setPen(QPen(self.cor("ambar"), 1.6))
        p.drawEllipse(c, 4, 4)
        self.rotulo(p, c + (QPointF(-17, 4) if s.forma in ("L", "I", "T") else QPointF(0, 14)), "CC", "ambar", Qt.AlignmentFlag.AlignHCenter)


PLANO_ALMA, PLANO_MESAS = "alma", "mesas"
ENVOLTORIA = ""


class CroquiBarra(QWidget):
    """A barra com apoios, travamentos e cargas e, embaixo, momento (no lado tracionado), cortante e flecha: envoltória
    das combinações ou uma delas, no plano da alma ou no das mesas."""

    ESQ, DIR = 104, 92

    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("croquiBarra")
        self.setMinimumSize(420, 330)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.dados: bc.DadosBarra | None = None
        self.resultado: bc.ResultadoBarra | None = None
        self.plano, self.combinacao = PLANO_ALMA, ENVOLTORIA

    def definir(self, dados: bc.DadosBarra, resultado: bc.ResultadoBarra | None = None) -> None:
        self.dados, self.resultado = dados, resultado
        self.update()

    def ver(self, plano: str | None = None, combinacao: str | None = None) -> None:
        self.plano = self.plano if plano is None else plano
        self.combinacao = self.combinacao if combinacao is None else combinacao
        self.update()

    def curvas(self) -> list[tuple[str, str, np.ndarray, list[np.ndarray], bool]]:
        """(título, unidade, x, curvas, positivo para baixo) dos três diagramas."""
        r = self.resultado
        alma = self.plano == PLANO_ALMA
        u_m, u_f = un.unidade_de_apresentacao("momento"), un.unidade_de_apresentacao("forca")
        inercia = r.secao.ix if alma else r.secao.iy

        def grupo(lista, nome, fator) -> list[np.ndarray]:
            curvas = [getattr(e, nome) * fator for c, e in lista if self.combinacao in (ENVOLTORIA, c)]
            if not curvas:                                      # combinação do outro estado-limite
                return []
            return curvas if len(curvas) == 1 else [np.max(curvas, axis=0), np.min(curvas, axis=0)]
        x = r.ultimas[0][1].x

        def flechas() -> list[np.ndarray]:
            if r.secao.forma != pd.L or not do.e_dobrada(r.secao):
                return grupo(r.servico, "wy" if alma else "wx", 1.0 / (E * inercia))
            curvas = []                                         # seção livre: a carga de um plano também desloca o outro
            for c, e in r.servico:
                if self.combinacao in (ENVOLTORIA, c):
                    ix, iy, cruzadas = bc.flecha_livre_da_cantoneira(r.dados, r.secao, e)
                    w = (e.wy / ix if alma else e.wx / iy) / E
                    curvas.append(w + np.where(w < 0, -1e3, 1e3) * cruzadas["Flecha" if alma else "Flecha lateral"])
            return curvas if len(curvas) < 2 else [np.max(curvas, axis=0), np.min(curvas, axis=0)]
        eixo = "x" if alma else "y"
        return [(f"M{eixo},sd", u_m, x, grupo(r.ultimas, "mx" if alma else "my", un.de_interna(1.0, "momento", u_m)), True),
                (f"V{'y' if alma else 'x'},sd", u_f, x, grupo(r.ultimas, "vy" if alma else "vx", un.de_interna(1.0, "forca", u_f)), False),
                ("Flecha", "mm", x, flechas(), True)]

    # --- desenho ---------------------------------------------------------------------------------------------------
    def paintEvent(self, _ev) -> None:
        t = tema.tokens()
        self.t = t
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(t["fundo_campo"]))
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(self.font().pointSizeF() - 0.5, 7.5))
        p.setFont(fonte)
        d = self.dados
        if d is None or d.vao <= 0:
            p.end()
            return
        self.x0, self.k = float(self.ESQ), (self.width() - self.ESQ - self.DIR) / d.comprimento
        topo = min(170.0, 0.36 * self.height())
        self._barra(p, topo)
        if self.resultado is None:
            p.setPen(QColor(t["texto_secundario"]))
            p.drawText(QRectF(0, topo, self.width(), self.height() - topo), Qt.AlignmentFlag.AlignCenter,
                       "Clique em Calcular (F5) para ver os diagramas")
        else:
            curvas = self.curvas()
            alto = (self.height() - topo - 6) / len(curvas)
            for i, c in enumerate(curvas):
                self._diagrama(p, topo + i * alto, alto, *c)
        p.end()

    def _px(self, x: float) -> float:
        return self.x0 + self.k * x

    def _texto(self, p: QPainter, x: float, y: float, texto: str, cor: str = "texto", centro: bool = True) -> None:
        """Texto com o fundo da figura por baixo, sempre dentro da área."""
        w = p.fontMetrics().horizontalAdvance(texto) + 6
        x = min(max(x - w / 2 if centro else x, 2.0), self.width() - w - 2.0)
        caixa = QRectF(x, y - 8, w, 16)
        p.fillRect(caixa, QColor(self.t["fundo_campo"]))
        p.setPen(QColor(self.t[cor]))
        p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)

    def _seta(self, p: QPainter, a: QPointF, b: QPointF, cor: str) -> None:
        p.setPen(QPen(QColor(self.t[cor]), 1.4))
        p.drawLine(a, b)
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        p.setBrush(QBrush(QColor(self.t[cor])))
        p.drawPolygon(QPolygonF([b, *(b - QPointF(7 * math.cos(ang + s), 7 * math.sin(ang + s)) for s in (-0.42, 0.42))]))
        p.setBrush(Qt.BrushStyle.NoBrush)

    def _barra(self, p: QPainter, topo: float) -> None:
        d, t = self.dados, self.t
        u_q, u_f = un.unidade_de_apresentacao("forca_por_comprimento"), un.unidade_de_apresentacao("forca")
        n = un.formatar_numero
        y = topo - 46.0
        a, b = self._px(0), self._px(d.comprimento)
        linha = tc.linha_da_terca(d, (1.0,) * d.numero_vaos) if d.esquema == bc.CONTINUA else None
        # cargas distribuídas: uma faixa por ação, da barra para cima
        nivel = y - (14 if d.mesa_contida else 8)
        acoes = (("G", d.permanente, "texto_secundario"), ("Q", d.variavel, "petroleo"), ("V", d.vento, "ambar"))
        campo = "q" if self.plano == PLANO_ALMA else "qx"
        com_q = [(nome, getattr(c, campo), cor) for nome, c, cor in acoes if getattr(c, campo)]
        faixa = min(26.0, max((nivel - 24.0) / max(len(com_q), 1), 14.0))
        for nome, q, cor in com_q:
            p.setPen(QPen(QColor(t[cor]), 1.2))
            p.drawLine(QPointF(a, nivel - faixa + 8), QPointF(b, nivel - faixa + 8))
            passos = max(int((b - a) // 34), 2)
            for i in range(passos + 1):
                x = a + (b - a) * i / passos
                alto, baixo = QPointF(x, nivel - faixa + 8), QPointF(x, nivel)
                self._seta(p, *((alto, baixo) if q > 0 else (baixo, alto)), cor)
            valor = abs(un.de_interna(q, 'forca_por_comprimento', u_q))
            self._texto(p, (a + b) / 2, nivel - faixa / 2 + 4, f"{nome} {n(valor, 2 if valor >= 0.1 else 3)} {u_q}",
                        cor)
            nivel -= faixa
        total_p = [(nome, c.p, cor) for nome, c, cor in acoes if c.p] if self.plano == PLANO_ALMA else []
        if total_p:
            x = self._px(min(d.posicao_p, d.vao))
            para_cima = total_p[0][1] < 0
            de, ate = QPointF(x, max(nivel - 16, 14)), QPointF(x, y - 4)
            self._seta(p, *((ate, de) if para_cima else (de, ate)), total_p[0][2])
            self._texto(p, x, max(nivel - 22, 9), "P: " + " · ".join(f"{nome} {n(un.de_interna(v, 'forca', u_f), 2)}" for nome, v, _ in total_p)
                        + f" {u_f}", total_p[0][2])
        # barra, travamentos e apoios
        p.setPen(QPen(QColor(t["texto"]), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawLine(QPointF(a, y), QPointF(b, y))
        if d.mesa_contida:
            p.setPen(QPen(QColor(t["petroleo"]), 1.2))
            for i in range(int((b - a) // 9)):
                p.drawLine(QPointF(a + 9 * i, y - 3), QPointF(a + 9 * i + 5, y - 7))
        if linha is not None:                                                   # no transpasse, o segundo perfil logo abaixo
            p.setPen(QPen(QColor(t["petroleo"]), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            for k in range(1, d.numero_vaos):
                de, ate = linha.transpasse(k)
                p.drawLine(QPointF(self._px(de), y + 4), QPointF(self._px(ate), y + 4))
            if d.parafuso_diametro and self.plano == PLANO_ALMA:                # nas pontas do transpasse e nos suportes
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(QColor(t["ambar"])))
                for x, dy in tc.linhas_de_parafusos(d, linha):
                    p.drawEllipse(QPointF(self._px(x), y + dy), 2.6, 2.6)
                p.setBrush(Qt.BrushStyle.NoBrush)
        travas = tc.travamentos_da_linha(d, linha) if linha is not None else [d.lb * i for i in range(1, d.travamentos + 1)]
        for x in map(self._px, travas):
            p.setPen(QPen(QColor(t["petroleo"]), 2))
            p.drawLine(QPointF(x - 5, y - 5), QPointF(x + 5, y + 5))
            p.drawLine(QPointF(x - 5, y + 5), QPointF(x + 5, y - 5))
        for x in linha.apoios if linha is not None else ():
            self._apoio(p, self._px(x), y + 4, False, 1)
        if linha is None:
            self._apoio(p, a, y, d.esquema != bc.BIAPOIADA, -1)
        if linha is None and d.esquema != bc.BALANCO:
            self._apoio(p, b, y, d.esquema == bc.BIENGASTADA, 1)
        for nome, c, cor in acoes:
            if c.n:
                esquerda = QPointF(a - 62, y), QPointF(a - 14, y)
                self._seta(p, *(esquerda if c.n > 0 else esquerda[::-1]), cor)
        com_n = [(nome, c.n, cor) for nome, c, cor in acoes if c.n]
        for i, (nome, v, cor) in enumerate(reversed(com_n)):                    # à esquerda da barra, uma linha por ação
            self._texto(p, 4, y - 14 - 15 * i, f"N {nome} {n(un.de_interna(v, 'forca', u_f), 2)} {u_f}", cor, centro=False)
        # cota do vão e dos travamentos
        yc = topo - 14
        marcas = list(linha.apoios) if linha is not None else [d.lb * i for i in range(d.travamentos + 2)]
        p.setPen(QPen(QColor(t["texto_secundario"]), 1))
        p.drawLine(QPointF(a, yc), QPointF(b, yc))
        for m in marcas:
            p.drawLine(QPointF(self._px(m) - 4, yc + 4), QPointF(self._px(m) + 4, yc - 4))
        if len(marcas) > 2 and self.k * min(q - o for o, q in itertools.pairwise(marcas)) > (44 if linha is not None else 60):
            for m, m2 in itertools.pairwise(marcas):
                self._texto(p, self._px((m + m2) / 2), yc, _f(m2 - m, 2))
            self._texto(p, b + 46, yc, f"= {_f(d.comprimento, 2)} m")
        else:
            self._texto(p, (a + b) / 2, yc, f"{_f(d.comprimento, 2)} m")

    def _apoio(self, p: QPainter, x: float, y: float, engaste: bool, lado: int) -> None:
        cor = QColor(self.t["texto"])
        p.setPen(QPen(cor, 1.5))
        if engaste:
            p.drawLine(QPointF(x, y - 14), QPointF(x, y + 14))
            for i in range(5):
                p.drawLine(QPointF(x, y - 12 + 6 * i), QPointF(x + 7 * lado, y - 7 + 6 * i))
            return
        p.setBrush(QBrush(QColor(self.t["fundo_campo"])))
        p.drawPolygon(QPolygonF([QPointF(x, y + 2), QPointF(x - 8, y + 15), QPointF(x + 8, y + 15)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(x - 11, y + 18), QPointF(x + 11, y + 18))

    def _diagrama(self, p: QPainter, y0: float, alto: float, titulo: str, unidade: str, x: np.ndarray, curvas: list[np.ndarray],
                  para_baixo: bool) -> None:
        t = self.t
        a, b = self._px(0), self._px(self.dados.comprimento)
        p.setPen(QColor(t["texto_secundario"]))
        p.drawText(QRectF(6, y0, self.ESQ - 10, alto), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"{titulo}\n({unidade})")
        maior = max((float(c.max()) for c in curvas), default=0.0)
        menor = min((float(c.min()) for c in curvas), default=0.0)
        maior, menor = max(maior, 0.0), min(menor, 0.0)
        util = alto - 40.0
        escala = util / (maior - menor) if maior - menor > 1e-6 else 0.0
        eixo = y0 + 20 + (-menor if para_baixo else maior) * escala if escala else y0 + alto / 2
        sinal = 1.0 if para_baixo else -1.0
        for c in curvas:
            pts = [QPointF(self._px(float(xx)), eixo + sinal * escala * float(v)) for xx, v in zip(x, c, strict=True)]
            fundo = QColor(t["petroleo"])
            fundo.setAlpha(46)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(fundo))
            p.drawPolygon(QPolygonF([QPointF(a, eixo), *pts, QPointF(b, eixo)]))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(t["petroleo"]), 1.8))
            p.drawPolyline(QPolygonF(pts))
        p.setPen(QPen(QColor(t["texto"]), 1.2))
        p.drawLine(QPointF(a, eixo), QPointF(b, eixo))
        if not escala:
            return
        casas = 1 if max(maior, -menor) >= 10 else 2
        for v, c, i in ((maior, *_onde(curvas, 1)), (menor, *_onde(curvas, -1))):
            if abs(v) > 0.01 * max(maior, -menor):
                fora = 9 if sinal * v > 0 else -9
                self._texto(p, self._px(float(x[i])), eixo + sinal * escala * float(c[i]) + fora, un.formatar_numero(abs(v), casas))


def _onde(curvas: list[np.ndarray], sinal: int) -> tuple[np.ndarray, int]:
    c = max(curvas, key=lambda v: float((sinal * v).max()))
    return c, int((sinal * c).argmax())
