"""Capturas visuais do candidato VTK no Qt (I.2, ADR-0005). Ver `capturas_cena.py`.

Acabamento pela prática recomendada do VTK: suavização (MSAA da janela; o FXAA junto com a oclusão ambiente
apaga a imagem no VTK 9.5), arestas por
`vtkFeatureEdges` com largura em pixels, oclusão ambiente (`UseSSAO`) e transparência por mistura alfa (o depth peeling com MSAA falhou no teste).
Mesmo modelo de luz do three.js: luz ambiente 0,35 e uma luz da câmera de 0,75, de cima e da esquerda.

Uso: python -m tools.ensaio_renderer.captura_vtk --saida pasta
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tools.ensaio_renderer import capturas_cena as cc
from tools.ensaio_renderer import medicao as md   # noqa: F401  (ambiente sem escala de tela)


def rodar(saida: str) -> dict:
    import vtkmodules.qt
    vtkmodules.qt.PyQtImpl = "PySide6"
    from PySide6.QtWidgets import QApplication
    from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
    import vtkmodules.vtkInteractionStyle  # noqa: F401
    from vtkmodules.vtkCommonCore import vtkPoints, vtkVersion
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPlane, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkFeatureEdges
    from vtkmodules.vtkIOImage import vtkPNGWriter
    from vtkmodules.vtkRenderingCore import (
        vtkActor, vtkLight, vtkPolyDataMapper, vtkRenderer, vtkWindowToImageFilter,
    )
    import numpy as np

    app = QApplication.instance() or QApplication(sys.argv)
    destino = Path(saida)
    destino.mkdir(parents=True, exist_ok=True)

    widget = QVTKRenderWindowInteractor()
    widget.resize(cc.LARGURA, cc.ALTURA)
    widget.setWindowTitle("Capturas VTK")
    rw = widget.GetRenderWindow()
    rw.SetMultiSamples(8)
    rw.SetAlphaBitPlanes(1)
    widget.show()
    app.processEvents()
    ren = vtkRenderer()
    ren.SetBackground(*cc.COR_FUNDO)
    # Depth peeling junto com o MSAA apagou as lajes transparentes no teste (VTK 9.5.2, Mesa): fica a mistura
    # alfa simples, a mesma do three.js
    ren.SetUseDepthPeeling(0)
    ren.UseSSAOOn()
    ren.SetSSAORadius(0.6)
    ren.SetSSAOBias(0.01)
    ren.SetSSAOKernelSize(64)
    ren.SSAOBlurOn()
    ren.AutomaticLightCreationOff()
    luz = vtkLight()
    luz.SetLightTypeToCameraLight()
    luz.SetPosition(-0.4, 0.6, 1.0)
    luz.SetFocalPoint(0.0, 0.0, 0.0)
    luz.SetIntensity(1.0)
    ren.AddLight(luz)
    rw.AddRenderer(ren)
    widget.Initialize()

    atores: dict[str, tuple] = {}

    def poly_de(g):
        pontos = vtkPoints()
        pontos.SetDataTypeToDouble()
        pontos.SetData(numpy_to_vtk(np.ascontiguousarray(g.posicoes, dtype=np.float64), deep=True))
        tri = g.triangulos.astype(np.int64)
        celulas = vtkCellArray()
        celulas.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * len(tri) + 1, 3, dtype=np.int64), deep=True),
                        numpy_to_vtkIdTypeArray(tri.ravel(), deep=True))
        poly = vtkPolyData()
        poly.SetPoints(pontos)
        poly.SetPolys(celulas)
        return poly

    def carregar(utm: bool):
        for solido, linhas in atores.values():
            ren.RemoveActor(solido)
            ren.RemoveActor(linhas)
        atores.clear()
        for nome, g in cc.grupos(utm=utm).items():
            poly = poly_de(g)
            m = vtkPolyDataMapper()
            m.SetInputData(poly)
            m.ScalarVisibilityOff()
            solido = vtkActor()
            solido.SetMapper(m)
            cor = {"selecao": cc.COR_SELECAO, "lajes": cc.COR_LAJE}.get(nome, cc.COR_CONCRETO)
            pr = solido.GetProperty()
            pr.SetColor(*cor)
            pr.SetAmbientColor(*cor)
            pr.SetAmbient(0.35)
            pr.SetDiffuse(0.75)
            pr.SetSpecular(0.0)
            pr.SetInterpolationToFlat()
            arestas = vtkFeatureEdges()
            arestas.SetInputData(poly)
            arestas.BoundaryEdgesOff()
            arestas.FeatureEdgesOn()
            arestas.SetFeatureAngle(20.0)
            arestas.ManifoldEdgesOff()
            arestas.NonManifoldEdgesOff()
            arestas.ColoringOff()
            ml = vtkPolyDataMapper()
            ml.SetInputConnection(arestas.GetOutputPort())
            ml.ScalarVisibilityOff()
            linhas = vtkActor()
            linhas.SetMapper(ml)
            pl = linhas.GetProperty()
            pl.LightingOff()
            if nome == "selecao":
                pl.SetColor(*[c * 0.45 for c in cc.COR_SELECAO])
                pl.SetLineWidth(cc.LARGURA_ARESTA_SELECAO)
            else:
                pl.SetColor(*cc.COR_ARESTA)
                pl.SetLineWidth(cc.LARGURA_ARESTA)
            ren.AddActor(solido)
            ren.AddActor(linhas)
            atores[nome] = (solido, linhas)

    cam = ren.GetActiveCamera()
    cam.SetViewAngle(cc.CAMPO_VISAO)
    resultado = {"candidato": f"VTK {vtkVersion.GetVTKVersion()}", "vistas": {}}
    carregado_utm = None
    for v in cc.VISTAS:
        if carregado_utm is not v.utm:
            carregar(v.utm)
            carregado_utm = v.utm
        cam.SetPosition(*v.olho)
        cam.SetFocalPoint(*v.alvo)
        cam.SetViewUp(*v.cima)
        cam.SetClippingRange(v.perto, v.longe)
        transp = v.lajes_transparentes
        atores["lajes"][0].GetProperty().SetOpacity(cc.OPACIDADE_LAJE_TRANSPARENTE if transp else 1.0)
        for a in atores["selecao"]:
            a.SetVisibility(v.selecao)
        plano = None
        if v.corte:
            plano = vtkPlane()
            plano.SetOrigin(*v.corte[0])
            plano.SetNormal(*v.corte[1])
        for solido, linhas in atores.values():
            for a in (solido, linhas):
                a.GetMapper().RemoveAllClippingPlanes()
                if plano is not None:
                    a.GetMapper().AddClippingPlane(plano)
        rw.Render()
        rw.Render()
        captura = vtkWindowToImageFilter()
        captura.SetInput(rw)
        captura.SetInputBufferTypeToRGB()
        captura.ReadFrontBufferOff()
        captura.Update()
        escritor = vtkPNGWriter()
        escritor.SetFileName(str(destino / f"vtk-{v.nome}.png"))
        escritor.SetInputConnection(captura.GetOutputPort())
        escritor.Write()
        resultado["vistas"][v.nome] = f"vtk-{v.nome}.png"
    caps = rw.ReportCapabilities() or ""
    resultado["opengl"] = next((l.split(":", 1)[1].strip() for l in caps.splitlines()
                                if "renderer string" in l.lower()), "")
    resultado["framebuffer"] = list(rw.GetSize())
    resultado["amostras_msaa"] = rw.GetMultiSamples()
    widget.close()
    widget.Finalize()
    (destino / "vtk.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    return resultado


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--saida", required=True)
    print(rodar(p.parse_args().saida))
