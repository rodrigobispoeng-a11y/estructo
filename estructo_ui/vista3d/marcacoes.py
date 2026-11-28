"""Marcações por cima da vista 3D (thread «Visualizador 3D», pedido do Eng. Rodrigo de 27/11/2026, como as do Trimble
Connect): nuvem de revisão, seta, linha, texto com chamada e desenho livre, em magenta.

As marcações guardam pontos 3D (presos ao modelo: na face sob o cursor ou, no vazio, no plano do foco da câmera) e são
redesenhadas na tela a cada quadro, então acompanham a órbita, o zoom e o panorama. O traçado na tela (arcos da nuvem,
ponta da seta, chamada) vem de `estructo.desenho.marcacao_tela`.
"""
from __future__ import annotations

from estructo.desenho import marcacao_tela as mt
from estructo.modelo.anotacoes import COR_MARCACAO, Marcacao

LARGURA_MARCACAO = 2.0
TAMANHO_TEXTO_MARCACAO = 18
FOLGA_SUBLINHADO_PX = 3.0


def cor_rgb(cor: str) -> tuple[float, float, float]:
    return tuple(int(cor[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


class CamadaMarcacoes:
    """As marcações de uma vista (e a prévia da que está sendo desenhada), como atores 2D no renderer do VTK."""

    def __init__(self, renderer) -> None:
        self.renderer = renderer
        self.marcacoes: list[Marcacao] = []
        self.previa: Marcacao | None = None
        self._atores: list = []
        self._observador = renderer.ren.AddObserver("StartEvent", lambda *_: self.atualizar())

    # --- pontos -----------------------------------------------------------------------------------------------------
    def ponto_3d(self, x: float, y: float) -> tuple[float, float, float]:
        """O ponto 3D do pixel: na face do modelo sob o cursor; no vazio, no plano do foco da câmera (de frente)."""
        achado = self.renderer.ponto_na_superficie(int(round(x)), int(round(y)))
        if achado is not None:
            return tuple(float(c) for c in achado[0])
        ren = self.renderer.ren
        cam = ren.GetActiveCamera()
        ren.SetWorldPoint(*cam.GetFocalPoint(), 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(float(x), float(y), z)
        ren.DisplayToWorld()
        wx, wy, wz, w = ren.GetWorldPoint()
        return (wx / w, wy / w, wz / w) if w else tuple(cam.GetFocalPoint())

    def na_tela(self, p) -> tuple[float, float]:
        return self.renderer.ponto_na_tela(p)

    # --- desenho ----------------------------------------------------------------------------------------------------
    def limpar(self) -> None:
        self.marcacoes = []
        self.previa = None
        self.atualizar()

    def remover(self) -> None:
        for ator in self._atores:
            self.renderer.ren.RemoveActor2D(ator)
        self._atores = []
        if self._observador is not None:
            self.renderer.ren.RemoveObserver(self._observador)
            self._observador = None

    def tracos(self, m: Marcacao) -> list[list[tuple[float, float]]]:
        """As polilinhas da marcação na tela (px)."""
        tela = [self.na_tela(p) for p in m.pontos]
        if m.tipo == "Nuvem" and len(tela) == 2:
            pts = mt.nuvem(*tela)
            return [pts] if pts else [[tela[0], (tela[1][0], tela[0][1]), tela[1], (tela[0][0], tela[1][1]),
                                       tela[0]]]
        if m.tipo == "Seta" and len(tela) == 2:
            a, b = mt.ponta_seta(*tela)
            return [tela, [a, tela[1], b]]
        if m.tipo == "Texto" and len(tela) == 2:
            linha, _canto, _al = mt.chamada_texto(tela[0], tela[1], self._largura_texto(m.texto))
            return [linha]
        return [tela] if len(tela) >= 2 else []

    def _largura_texto(self, texto: str) -> float:
        from vtkmodules.vtkRenderingCore import vtkTextActor
        ator = vtkTextActor()
        ator.SetInput(texto or " ")
        self._estilo_texto(ator, COR_MARCACAO)
        caixa = [0.0] * 4
        ator.GetBoundingBox(self.renderer.ren, caixa)
        return max(0.0, caixa[1] - caixa[0]) + 2 * FOLGA_SUBLINHADO_PX

    @staticmethod
    def _estilo_texto(ator, cor: str) -> None:
        tp = ator.GetTextProperty()
        tp.SetFontSize(TAMANHO_TEXTO_MARCACAO)
        tp.SetFontFamilyToArial()
        tp.SetColor(*cor_rgb(cor))
        tp.SetJustificationToLeft()
        tp.SetVerticalJustificationToBottom()

    def atualizar(self) -> None:
        """Refaz os atores 2D com a câmera atual (chamado no começo de cada quadro)."""
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D, vtkTextActor
        ren = self.renderer.ren
        for ator in self._atores:
            ren.RemoveActor2D(ator)
        self._atores = []
        todas = [*self.marcacoes, *([self.previa] if self.previa is not None else [])]
        por_cor: dict[str, list] = {}
        for m in todas:
            por_cor.setdefault(m.cor, []).extend(self.tracos(m))
        for cor, tracos in por_cor.items():
            pts, linhas = vtkPoints(), vtkCellArray()
            for traco in tracos:
                linhas.InsertNextCell(len(traco))
                for x, y in traco:
                    linhas.InsertCellPoint(pts.InsertNextPoint(x, y, 0.0))
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetLines(linhas)
            mapper = vtkPolyDataMapper2D()
            mapper.SetInputData(poly)
            ator = vtkActor2D()
            ator.SetMapper(mapper)
            pr = ator.GetProperty()
            pr.SetColor(*cor_rgb(cor))
            pr.SetLineWidth(LARGURA_MARCACAO)
            ren.AddActor2D(ator)
            self._atores.append(ator)
        for m in todas:
            if m.tipo != "Texto" or len(m.pontos) != 2 or not m.texto:
                continue
            a, t = (self.na_tela(p) for p in m.pontos)
            _linha, canto, _al = mt.chamada_texto(a, t, self._largura_texto(m.texto))
            rotulo = vtkTextActor()
            rotulo.SetInput(m.texto)
            self._estilo_texto(rotulo, m.cor)
            rotulo.SetPosition(canto[0] + FOLGA_SUBLINHADO_PX, canto[1] + FOLGA_SUBLINHADO_PX)
            ren.AddActor2D(rotulo)
            self._atores.append(rotulo)


def imagem_da_vista(renderer):
    """A vista como está na tela (modelo e marcações), em QImage RGB, para a captura da anotação."""
    import numpy as np
    from PySide6.QtGui import QImage
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    janela = renderer.janela
    janela.Render()
    filtro = vtkWindowToImageFilter()
    filtro.SetInput(janela)
    filtro.SetInputBufferTypeToRGB()
    filtro.ReadFrontBufferOff()
    filtro.Update()
    img = filtro.GetOutput()
    largura, altura, _ = img.GetDimensions()
    arr = np.ascontiguousarray(vtk_to_numpy(img.GetPointData().GetScalars()).reshape(altura, largura, 3)[::-1])
    return QImage(arr.data, largura, altura, 3 * largura, QImage.Format.Format_RGB888).copy()


def camera_da_vista(renderer) -> dict:
    """A câmera da vista para guardar na anotação (graus no campo de visão)."""
    c = renderer.ren.GetActiveCamera()
    return {"foco": tuple(float(v) for v in c.GetFocalPoint()), "posicao": tuple(float(v) for v in c.GetPosition()),
            "cima": tuple(float(v) for v in c.GetViewUp()), "ortogonal": bool(c.GetParallelProjection()),
            "campo": float(c.GetViewAngle()), "escala": float(2 * c.GetParallelScale())}
