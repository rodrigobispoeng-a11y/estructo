"""Cubo de vistas no canto superior direito da vista 3D (pedido do Eng. Rodrigo, 23/11/2026; referência: ViewCube
do AutoCAD, como o cubo do visualizador de interação do pilar, P.12d3): segue a câmera principal; clique numa face
olha de frente para ela (ortogonal), numa aresta ou num vértice olha na diagonal (perspectiva).

Num renderizador próprio na camada de cima da mesma janela VTK, para sair também no desenho fora da tela das capturas.
"""
from __future__ import annotations

import numpy as np

# vtkVectorText só tem ASCII: sem acentos nos rótulos
FACES = (("XPlus", "DIREITA"), ("XMinus", "ESQUERDA"), ("YPlus", "TRASEIRA"), ("YMinus", "FRENTE"), ("ZPlus", "TOPO"),
         ("ZMinus", "BASE"))
VIEWPORT = (0.85, 0.78, 0.99, 0.99)         # canto superior direito (x0, y0, x1, y1 normalizados)
LIMIAR = 0.30                                  # |p| > isso (cubo de lado 1): o clique pega a aresta/vértice desse eixo


class CuboVistas:
    def __init__(self, janela, ren_principal) -> None:
        from vtkmodules.vtkRenderingAnnotation import vtkAnnotatedCubeActor
        from vtkmodules.vtkRenderingCore import vtkRenderer

        self.janela, self.ren = janela, ren_principal
        cubo = vtkAnnotatedCubeActor()
        for face, txt in FACES:
            getattr(cubo, f"Set{face}FaceText")(txt)
        cubo.SetFaceTextScale(0.095)
        prop = cubo.GetCubeProperty()                 # cinza claro fosco, arestas cinza (como o cubo do pilar)
        prop.SetColor(0.86, 0.87, 0.89)
        prop.SetAmbient(0.70)
        prop.SetDiffuse(0.35)
        prop.SetSpecular(0.0)
        prop.SetEdgeVisibility(True)
        prop.SetEdgeColor(0.45, 0.47, 0.50)
        prop.SetLineWidth(1.0)
        cubo.SetTextEdgesVisibility(False)
        for f in ("X", "Y", "Z"):
            for sinal in ("Plus", "Minus"):
                fp = getattr(cubo, f"Get{f}{sinal}FaceProperty")()
                fp.SetColor(0.18, 0.20, 0.23)
                fp.SetAmbient(1.0)
                fp.SetDiffuse(0.0)
        self.ator = cubo
        self.ren_cubo = vtkRenderer()
        self.ren_cubo.SetViewport(*VIEWPORT)
        self.ren_cubo.SetLayer(1)
        self.ren_cubo.InteractiveOff()
        self.ren_cubo.AddViewProp(cubo)
        janela.SetNumberOfLayers(max(2, janela.GetNumberOfLayers()))
        janela.AddRenderer(self.ren_cubo)
        ren_principal.GetActiveCamera().AddObserver("ModifiedEvent", lambda *_: self.seguir())
        self.seguir()

    def seguir(self) -> None:
        """A câmera do cubo olha na mesma direção da principal, com o mesmo «para cima»."""
        cam, c2 = self.ren.GetActiveCamera(), self.ren_cubo.GetActiveCamera()
        d = np.subtract(cam.GetPosition(), cam.GetFocalPoint())
        n = float(np.linalg.norm(d)) or 1.0
        c2.SetFocalPoint(0.0, 0.0, 0.0)
        c2.SetPosition(*(d / n * 4.4))
        c2.SetViewUp(*cam.GetViewUp())
        c2.SetParallelProjection(False)
        self.ren_cubo.ResetCameraClippingRange()

    def contem(self, x: int, y: int) -> bool:
        """O pixel (do VTK, origem embaixo à esquerda) cai no quadro do cubo."""
        w, h = (max(1, v) for v in self.janela.GetSize())
        return VIEWPORT[0] <= x / w <= VIEWPORT[2] and VIEWPORT[1] <= y / h <= VIEWPORT[3]

    def direcao(self, x: int, y: int):
        """Direção da vista (de onde a câmera olha, a partir do alvo) para o clique no cubo; None fora dele."""
        if not self.contem(x, y):
            return None
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        pk = vtkCellPicker()
        pk.SetTolerance(0.0005)
        if not pk.Pick(x, y, 0.0, self.ren_cubo):
            return None
        return direcao_do_ponto(pk.GetPickPosition())


def direcao_do_ponto(p) -> tuple | None:
    """Ponto na superfície do cubo de lado 1 → direção: a face (um eixo), a aresta (dois) ou o vértice (três)."""
    d = tuple(float(np.sign(c)) if abs(c) > LIMIAR else 0.0 for c in p)
    return d if any(d) else None
