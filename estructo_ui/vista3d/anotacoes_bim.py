"""Chamadas «ø@esp» e cotas presas ao modelo, por cima da vista 3D no estilo «Detalhe BIM» (pedido do Eng. Rodrigo de
30/11 e 01/12/2026). Os pontos são 3D (`estructo.colisao.anotacoes3d`) e o traçado na tela se refaz a cada quadro, então
acompanha a órbita, o zoom e o panorama. Os textos saem em Romans (os traços da `estructo.desenho.fonte_romans`, como no
2D), afastados das linhas; contorno e texto em cinza-escuro, a linha de chamada mais fina."""
from __future__ import annotations

import math

from estructo.colisao import anotacoes3d as an
from estructo.desenho import fonte_romans as fr

COR_TEXTO = (0.13, 0.14, 0.16)
COR_LINHA = (0.25, 0.27, 0.30)
ALTURA_TEXTO_PX = 11.0          # altura das maiúsculas na tela (px lógicos; a captura em alta resolução multiplica)
LARGURA_TEXTO = 1.4
LARGURA_LINHA = 1.0


class CamadaAnotacoesBIM:
    """Atores 2D do VTK com as chamadas e as cotas; `escala` multiplica tamanhos (captura ampliada para a prancha)."""

    def __init__(self, renderer) -> None:
        self.renderer = renderer
        self.chamadas: list[an.Chamada3D] = []
        self.cotas: list[an.Cota3D] = []
        self.escala = 1.0
        self.oculta = False                     # captura ampliada: as anotações vão pintadas por cima (pintar)
        self.caixa3d: tuple | None = None       # ((x0, y0, z0), (x1, y1, z1)) do modelo: as colunas das chamadas fora dela
        self._atores: list = []
        self._observador = renderer.ren.AddObserver("StartEvent", lambda *_: self.atualizar())

    def definir(self, chamadas=(), cotas=(), caixa3d=None) -> None:
        self.chamadas, self.cotas, self.caixa3d = list(chamadas), list(cotas), caixa3d
        self.atualizar()

    def remover(self) -> None:
        self._limpar()
        if self._observador is not None:
            self.renderer.ren.RemoveObserver(self._observador)
            self._observador = None

    def _limpar(self) -> None:
        for ator in self._atores:
            self.renderer.ren.RemoveViewProp(ator)
        self._atores = []

    def _caixa_na_tela(self, pontos) -> tuple[float, float, float, float]:
        tela = [self.renderer.ponto_na_tela(p) for p in pontos]
        if self.caixa3d is not None:              # a caixa do modelo, sem a sombra no chão
            (x0, y0, z0), (x1, y1, z1) = self.caixa3d
            tela += [self.renderer.ponto_na_tela((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        xs, ys = [p[0] for p in tela], [p[1] for p in tela]
        return min(xs), min(ys), max(xs), max(ys)

    def tracos(self) -> tuple[list, list]:
        """(linhas, textos): polilinhas na tela (px) das linhas e dos traços das letras."""
        k = self.escala
        h = ALTURA_TEXTO_PX * k
        linhas, textos = [], []
        if self.cotas:
            for c in self.cotas:
                a, b = (self.renderer.ponto_na_tela(p) for p in c.linha)
                chs = [tuple(self.renderer.ponto_na_tela(p) for p in ch) for ch in c.chamadas()]
                polis, w = fr.tracos_do_texto(c.texto, h)
                if math.dist(a, b) < 1.3 * w + h:      # o texto não cabe na cota: ela sai (não embola na aresta)
                    continue
                t = an.cota_na_tela(a, b, chs, w, h)
                linhas += [list(x) for x in t.tracos]
                textos += an.girar_tracos(polis, t.texto_origem, t.angulo)
        if self.chamadas:
            ancoras = [self.renderer.ponto_na_tela(c.ancora) for c in self.chamadas]
            caixa = self._caixa_na_tela([c.ancora for c in self.chamadas])
            formas = [fr.tracos_do_texto(c.texto, h) for c in self.chamadas]
            largura_tela = float(self.renderer.ren.GetSize()[0])
            dispostas = an.dispor_chamadas(ancoras, [w for _p, w in formas], caixa, h, folga=14.0 * k,
                                           largura_tela=largura_tela or None)
            for (polis, _w), d in zip(formas, dispostas):
                linhas.append(list(d.linha))
                textos += an.girar_tracos(polis, d.texto_origem, 0.0)
        return linhas, textos

    def atualizar(self) -> None:
        self._limpar()
        if self.oculta or (not self.chamadas and not self.cotas):
            return
        linhas, textos = self.tracos()
        for tracos, cor, largura in ((linhas, COR_LINHA, LARGURA_LINHA), (textos, COR_TEXTO, LARGURA_TEXTO)):
            if tracos:
                self._ator(tracos, cor, largura * self.escala)

    def _ator(self, tracos, cor, largura) -> None:
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D
        pts, cel = vtkPoints(), vtkCellArray()
        for traco in tracos:
            if len(traco) < 2:
                continue
            cel.InsertNextCell(len(traco))
            for x, y in traco:
                cel.InsertCellPoint(pts.InsertNextPoint(float(x), float(y), 0.0))
        poly = vtkPolyData()
        poly.SetPoints(pts)
        poly.SetLines(cel)
        m = vtkPolyDataMapper2D()
        m.SetInputData(poly)
        ator = vtkActor2D()
        ator.SetMapper(m)
        pr = ator.GetProperty()
        pr.SetColor(*cor)
        pr.SetLineWidth(largura)
        self.renderer.ren.AddViewProp(ator)
        self._atores.append(ator)


def pintar(img, linhas, textos, fator: float, altura_tela: float) -> None:
    """As anotações (px da tela, y para cima) pintadas na imagem ampliada `fator` vezes (QImage, y para baixo)."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    for tracos, cor, largura in ((linhas, COR_LINHA, LARGURA_LINHA), (textos, COR_TEXTO, LARGURA_TEXTO)):
        caneta = QPen(QColor.fromRgbF(*cor))
        caneta.setWidthF(largura * fator)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(caneta)
        for t in tracos:
            if len(t) >= 2:
                p.drawPolyline(QPolygonF([QPointF(x * fator, (altura_tela - y) * fator) for x, y in t]))
    p.end()
