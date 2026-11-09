"""Candidato 1 do ensaio (I.2, ADR-0005): VTK dentro do Qt (QVTKRenderWindowInteractor).

Uma malha única (os elementos em lote, como o ADR-0005 recomenda), dados de célula com o índice do elemento,
seleção pelo `vtkHardwareSelector` (buffer de IDs na GPU), corte por plano no mapper.

Uso: python -m tools.ensaio_renderer.ensaio_vtk --conjunto 10k --saida resultado.json
"""
from __future__ import annotations

import argparse
import gc
import sys

import numpy as np

from tools.ensaio_renderer import cargas
from tools.ensaio_renderer import medicao as md


def rodar(conjunto: str, saida: str) -> dict:
    import vtkmodules.qt
    vtkmodules.qt.PyQtImpl = "PySide6"
    from PySide6.QtWidgets import QApplication
    from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  (fábrica do OpenGL)
    from vtkmodules.vtkCommonCore import vtkPoints, vtkVersion
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkDataObject, vtkPlane, vtkPolyData
    from vtkmodules.vtkRenderingCore import (
        vtkActor, vtkCoordinate, vtkHardwareSelector, vtkPolyDataMapper, vtkRenderer,
    )

    app = QApplication.instance() or QApplication(sys.argv)
    t_inicio = md.agora()
    malha = cargas.carregar(conjunto)
    resultado = {"candidato": "VTK", "versao": vtkVersion.GetVTKVersion(), **malha.resumo(),
                 "ambiente": md.ambiente(), "janela": [md.LARGURA, md.ALTURA]}
    vram0 = md.vram_usada_mb()
    mem0 = md.memoria()

    widget = QVTKRenderWindowInteractor()
    widget.resize(md.LARGURA, md.ALTURA)
    widget.setWindowTitle(f"Ensaio VTK — {conjunto}")
    widget.show()
    app.processEvents()
    rw = widget.GetRenderWindow()
    ren = vtkRenderer()
    ren.SetBackground(1.0, 1.0, 1.0)
    rw.AddRenderer(ren)
    widget.Initialize()

    def desenhar():
        rw.Render()
        rw.WaitForCompletion()

    t0 = md.agora()
    pontos = vtkPoints()
    vtk_pos = numpy_to_vtk(malha.posicoes, deep=False)        # vista do array numpy: editar = mexer no numpy
    pontos.SetData(vtk_pos)
    tri = malha.triangulos.astype(np.int64)
    celulas = vtkCellArray()
    celulas.SetData(numpy_to_vtkIdTypeArray(np.arange(0, 3 * len(tri) + 1, 3, dtype=np.int64), deep=True),
                    numpy_to_vtkIdTypeArray(tri.ravel(), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(pontos)
    poly.SetPolys(celulas)
    ids = numpy_to_vtk(malha.elemento[tri[:, 0]].astype(np.int32), deep=True)
    ids.SetName("elemento")
    poly.GetCellData().AddArray(ids)
    mapper = vtkPolyDataMapper()
    mapper.SetInputData(poly)
    mapper.ScalarVisibilityOff()
    ator = vtkActor()
    ator.SetMapper(mapper)
    ator.GetProperty().SetColor(0.62, 0.66, 0.70)
    ren.AddActor(ator)
    cam = ren.GetActiveCamera()
    cam.SetViewAngle(md.CAMPO_VISAO)
    centro, diagonal = md.enquadramento(malha.posicoes)
    cam.SetFocalPoint(*centro)
    cam.SetPosition(*md.posicao_orbita(centro, diagonal, 0.0))
    cam.SetViewUp(0, 0, 1)
    ren.ResetCameraClippingRange()
    desenhar()
    resultado["carga_malha_ms"] = round((md.agora() - t0) * 1000, 1)
    resultado["primeira_imagem_ms"] = round((md.agora() - t_inicio) * 1000, 1)   # janela, contexto e malha
    resultado["primeira_imagem_desde_processo_ms"] = md.desde_o_inicio_ms()
    app.processEvents()
    resultado["ate_interacao_ms"] = round((md.agora() - t_inicio) * 1000, 1)
    resultado["framebuffer"] = list(rw.GetSize())
    caps = rw.ReportCapabilities() or ""
    resultado["opengl"] = next((l.split(":", 1)[1].strip() for l in caps.splitlines()
                                if "renderer string" in l.lower()), "")
    resultado["memoria_carregado"] = md.memoria()
    vram1 = md.vram_usada_mb()
    resultado["vram_mb"] = None if vram0 is None or vram1 is None else round(vram1 - vram0, 1)

    # percurso: custo do quadro (desenho + término na GPU), sem esperar a sincronia vertical
    rw.SetSwapBuffers(False)
    tempos = []
    for grau in range(md.QUADROS):
        cam.SetPosition(*md.posicao_orbita(centro, diagonal, float(grau)))
        ren.ResetCameraClippingRange()
        t = md.agora()
        desenhar()
        tempos.append(md.agora() - t)
    rw.SetSwapBuffers(True)
    resultado["quadro"] = md.estatisticas(tempos)

    # edição → imagem: um elemento e um pavimento (10 % dos elementos)
    def editar(elementos, repeticoes):
        tempos = []
        for r in range(repeticoes):
            t = md.agora()
            cargas.deslocar(malha, elementos, 0.01 if r % 2 == 0 else -0.01)
            vtk_pos.Modified()
            pontos.Modified()
            desenhar()
            tempos.append(md.agora() - t)
        return md.estatisticas(tempos)
    resultado["edicao_elemento"] = editar(np.array([malha.n_elementos // 3]), md.REPETICOES_EDICAO)
    resultado["edicao_pavimento"] = editar(md.elementos_pavimento(malha), md.REPETICOES_PAVIMENTO)

    # seleção da barra fina alvo, antes e depois do corte
    seletor = vtkHardwareSelector()
    seletor.SetRenderer(ren)
    seletor.SetFieldAssociation(vtkDataObject.FIELD_ASSOCIATION_CELLS)
    olho, alvo, cima = md.camera_selecao(malha)

    def selecionar():
        cam.SetPosition(*olho)
        cam.SetFocalPoint(*alvo)
        cam.SetViewUp(*cima)
        ren.ResetCameraClippingRange()
        desenhar()
        coord = vtkCoordinate()
        coord.SetCoordinateSystemToWorld()
        coord.SetValue(*alvo)
        x, y = coord.GetComputedDisplayValue(ren)
        tempos, acertos = [], 0
        for _ in range(md.REPETICOES_SELECAO):
            t = md.agora()
            seletor.SetArea(int(x), int(y), int(x), int(y))
            sel = seletor.Select()
            elemento = None
            if sel.GetNumberOfNodes():
                lista = sel.GetNode(0).GetSelectionList()
                if lista is not None and lista.GetNumberOfTuples():
                    elemento = int(ids.GetValue(int(lista.GetValue(0))))
            tempos.append(md.agora() - t)
            acertos += elemento == malha.alvo
        return {**md.estatisticas(tempos), "acertos": acertos, "pixel": [int(x), int(y)]}
    resultado["selecao"] = selecionar()

    plano = vtkPlane()
    origem, normal = md.plano_corte(malha)
    plano.SetOrigin(*origem)
    plano.SetNormal(*normal)
    cam.SetFocalPoint(*centro)
    cam.SetPosition(*md.posicao_orbita(centro, diagonal, 30.0))
    cam.SetViewUp(0, 0, 1)
    ren.ResetCameraClippingRange()
    desenhar()
    t = md.agora()
    mapper.AddClippingPlane(plano)
    desenhar()
    resultado["corte_ms"] = round((md.agora() - t) * 1000, 2)
    resultado["selecao_apos_corte"] = selecionar()

    # descarregar (tudo o que guarda a malha, como o three.js descarta os buffers)
    ren.RemoveActor(ator)
    del ator, mapper, poly, celulas, pontos, vtk_pos, ids, tri, seletor
    gc.collect()
    desenhar()
    resultado["memoria_descarregado"] = md.memoria()
    vram2 = md.vram_usada_mb()
    resultado["vram_descarregado_mb"] = None if vram0 is None or vram2 is None else round(vram2 - vram0, 1)
    resultado["memoria_inicial"] = mem0
    widget.close()
    widget.Finalize()
    md.gravar(saida, resultado)
    return resultado


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--conjunto", choices=cargas.CONJUNTOS, required=True)
    p.add_argument("--saida", required=True)
    a = p.parse_args()
    r = rodar(a.conjunto, a.saida)
    print({k: r[k] for k in ("conjunto", "primeira_imagem_ms", "quadro", "selecao", "corte_ms") if k in r})
