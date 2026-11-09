"""Renderer VTK da `Cena3D` (I.3, ADR-0005 aprovado em 09/11/2026). Sem Qt: o widget fica em `widget.py`.

Os prismas vão em lotes, um por pavimento e tipo de elemento (proposta do ensaio I.2: poucos atores, cada um com
uma malha). Uma diferença só marca os lotes afetados; `atualizar()` refaz esses lotes antes do próximo desenho.
Cada lote tem dois atores: o sólido e as arestas. O modo (pavimento isolado, vizinhos esmaecidos, edifício) vira
visibilidade e opacidade por lote; a seleção é um lote à parte com a mesma geometria, desenhado na frente; o corte é um plano em todos os
mappers. Acabamento das capturas da I.2: luz da câmera, MSAA e oclusão ambiente (SSAO).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  (fábrica do OpenGL: antes de criar qualquer janela)

from estructo.cena3d import ESMAECIDO, NORMAL, OCULTO, Camera, PlanoCorte
from estructo_ui.vista3d.malha import malha_de_prismas

COR_FUNDO = (0.914, 0.929, 0.945)
COR_FUNDO_ESCURO = (0.11, 0.13, 0.14)
CORES_TIPO = {"Pilar": (0.765, 0.749, 0.718), "Viga": (0.784, 0.769, 0.737), "Laje": (0.835, 0.824, 0.800)}
COR_PADRAO = (0.784, 0.769, 0.737)
COR_SELECAO = (0.184, 0.498, 0.847)
COR_ARESTA = (0.15, 0.15, 0.15)
COR_ARESTA_ESMAECIDA = (0.55, 0.57, 0.60)
LARGURA_ARESTA = 1.5
LARGURA_ARESTA_SELECAO = 3.0
OPACIDADE_ESMAECIDA = 0.25


@dataclass
class Lote:
    chave: tuple[str, str]                   # (pavimento_id, tipo)
    prismas: dict[str, object] = field(default_factory=dict)
    solido: object = None                    # vtkActor
    linhas: object = None                    # vtkActor
    sujo: bool = True
    elementos: list[str] = field(default_factory=list)   # elemento_id por índice de prisma (para a seleção, I.4)


def _poly(pontos: np.ndarray, celulas: np.ndarray, tipo: str):
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    vp = vtkPoints()
    vp.SetDataTypeToDouble()
    vp.SetData(numpy_to_vtk(np.ascontiguousarray(pontos, dtype=np.float64), deep=True))
    k = celulas.shape[1] if len(celulas) else (3 if tipo == "polys" else 2)
    ca = vtkCellArray()
    ca.SetData(numpy_to_vtkIdTypeArray(np.arange(0, k * len(celulas) + 1, k, dtype=np.int64), deep=True),
               numpy_to_vtkIdTypeArray(np.ascontiguousarray(celulas, dtype=np.int64).ravel(), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(vp)
    if tipo == "polys":
        poly.SetPolys(ca)
    else:
        poly.SetLines(ca)
    return poly


class RendererVTK:
    """Implementa o protocolo `Renderer` da `estructo.cena3d` sobre um `vtkRenderer`."""

    def __init__(self, render_window=None, ssao: bool = True) -> None:
        from vtkmodules.vtkRenderingCore import vtkLight, vtkRenderer
        from vtkmodules.vtkRenderingCore import vtkMapper
        # estático (vale para todos os mappers do processo): faces e linhas coincidentes resolvidas por
        # deslocamento de profundidade, que o destaque da seleção usa para ficar na frente
        vtkMapper.SetResolveCoincidentTopologyToPolygonOffset()
        self.ren = vtkRenderer()
        self.ren.SetBackground(*COR_FUNDO)
        self.ren.AutomaticLightCreationOff()
        luz = vtkLight()
        luz.SetLightTypeToCameraLight()
        luz.SetPosition(-0.4, 0.6, 1.0)
        luz.SetFocalPoint(0.0, 0.0, 0.0)
        self.ren.AddLight(luz)
        if ssao:
            self.ren.UseSSAOOn()
            self.ren.SetSSAORadius(0.6)
            self.ren.SetSSAOBias(0.01)
            self.ren.SetSSAOKernelSize(32)
            self.ren.SSAOBlurOn()
        self.ssao = ssao
        self.janela = render_window
        if render_window is not None:
            render_window.AddRenderer(self.ren)
        self.lotes: dict[tuple[str, str], Lote] = {}
        self.local: dict[str, tuple[str, str]] = {}      # prisma_id → chave do lote
        self.estados: dict[str, str] = {}
        self.selecao: frozenset[str] = frozenset()
        self.lote_selecao = Lote(("", "selecao"))
        self.corte: PlanoCorte | None = None
        self._plano = None
        self._selecao_suja = False

    # --- protocolo Renderer -----------------------------------------------------------------
    def adicionar(self, prisma) -> None:
        chave = (prisma.pavimento_id, prisma.tipo)
        lote = self.lotes.get(chave)
        if lote is None:
            lote = self.lotes[chave] = Lote(chave)
        if prisma.id in self.local:
            self.remover(prisma.id)
        lote.prismas[prisma.id] = prisma
        lote.sujo = True
        self.local[prisma.id] = chave
        if prisma.elemento_id in self.selecao:
            self._selecao_suja = True

    def remover(self, prisma_id: str) -> None:
        chave = self.local.pop(prisma_id, None)
        if chave is None:
            return
        lote = self.lotes[chave]
        p = lote.prismas.pop(prisma_id)
        lote.sujo = True
        if p.elemento_id in self.selecao:
            self._selecao_suja = True

    def definir_selecao(self, ids: frozenset[str]) -> None:
        self.selecao = frozenset(ids)
        self._selecao_suja = True

    def definir_corte(self, plano: PlanoCorte | None) -> None:
        from vtkmodules.vtkCommonDataModel import vtkPlane
        self.corte = plano
        if plano is None:
            self._plano = None
        else:
            self._plano = vtkPlane()
            self._plano.SetOrigin(*plano.ponto)
            self._plano.SetNormal(*plano.normal)
        for lote in (*self.lotes.values(), self.lote_selecao):
            self._aplicar_corte(lote)

    def definir_camera(self, camera: Camera) -> None:
        c = self.ren.GetActiveCamera()
        c.SetFocalPoint(*camera.alvo)
        c.SetPosition(*camera.posicao)
        c.SetViewUp(*camera.cima)
        c.SetViewAngle(np.degrees(camera.campo_visao))
        c.SetParallelProjection(bool(camera.ortogonal))
        c.SetParallelScale(camera.escala_ortogonal / 2)
        self.ren.ResetCameraClippingRange()

    def definir_estados(self, estados: dict[str, str]) -> None:
        self.estados = dict(estados)
        for lote in self.lotes.values():
            self._aplicar_estado(lote)
        self._selecao_suja = True             # o destaque some junto com o pavimento oculto

    # --- leitura e desenho -------------------------------------------------------------------
    def camera(self) -> Camera:
        """A câmera como está no VTK (depois da órbita, do pan e do zoom do usuário)."""
        c = self.ren.GetActiveCamera()
        return Camera(tuple(c.GetFocalPoint()), tuple(c.GetPosition()), tuple(c.GetViewUp()),
                      bool(c.GetParallelProjection()), float(np.radians(c.GetViewAngle())),
                      2 * float(c.GetParallelScale()))

    def atualizar(self) -> int:
        """Refaz os lotes marcados pela diferença; devolve quantos foram refeitos."""
        refeitos = 0
        for chave in [k for k, lote in self.lotes.items() if lote.sujo]:
            lote = self.lotes[chave]
            if not lote.prismas:
                self._tirar(lote)
                del self.lotes[chave]
            else:
                self._montar(lote, CORES_TIPO.get(chave[1], COR_PADRAO))
                self._aplicar_estado(lote)
            refeitos += 1
        if self._selecao_suja:
            self._montar_selecao()
            self._selecao_suja = False
        return refeitos

    def desenhar(self) -> None:
        self.atualizar()
        if self.janela is not None:
            self.ren.ResetCameraClippingRange()
            self.janela.Render()

    def definir_fundo_escuro(self, escuro: bool) -> None:
        self.ren.SetBackground(*(COR_FUNDO_ESCURO if escuro else COR_FUNDO))

    # --- lotes -------------------------------------------------------------------------------
    def _tirar(self, lote: Lote) -> None:
        for ator in (lote.solido, lote.linhas):
            if ator is not None:
                self.ren.RemoveActor(ator)
        lote.solido = lote.linhas = None

    def _montar(self, lote: Lote, cor, largura: float = LARGURA_ARESTA, cor_aresta=COR_ARESTA) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        self._tirar(lote)
        prismas = list(lote.prismas.values())
        lote.elementos = [p.elemento_id for p in prismas]
        m = malha_de_prismas(prismas)
        poly = _poly(m.pontos, m.triangulos, "polys")
        ids = numpy_to_vtk(m.elemento.astype(np.int32), deep=True)
        ids.SetName("prisma")
        poly.GetCellData().AddArray(ids)
        ms = vtkPolyDataMapper()
        ms.SetInputData(poly)
        ms.ScalarVisibilityOff()
        solido = vtkActor()
        solido.SetMapper(ms)
        pr = solido.GetProperty()
        pr.SetColor(*cor)
        pr.SetAmbientColor(*cor)
        pr.SetAmbient(0.35)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.0)
        pr.SetInterpolationToFlat()
        ml = vtkPolyDataMapper()
        ml.SetInputData(_poly(m.pontos, m.arestas, "lines"))
        ml.ScalarVisibilityOff()
        linhas = vtkActor()
        linhas.SetMapper(ml)
        pl = linhas.GetProperty()
        pl.LightingOff()
        pl.SetColor(*cor_aresta)
        pl.SetLineWidth(largura)
        self.ren.AddActor(solido)
        self.ren.AddActor(linhas)
        lote.solido, lote.linhas, lote.sujo = solido, linhas, False
        self._aplicar_corte(lote)

    def _montar_selecao(self) -> None:
        """Mesma geometria do elemento (com furos e aberturas), desenhada na frente pelo deslocamento de
        profundidade do mapper; elemento de pavimento oculto pelo modo não aparece."""
        sel = self.lote_selecao
        sel.prismas = {p.id: p for lote in self.lotes.values() for p in lote.prismas.values()
                       if p.elemento_id in self.selecao and self.estados.get(p.pavimento_id, NORMAL) != OCULTO}
        if not sel.prismas:
            self._tirar(sel)
            return
        self._montar(sel, COR_SELECAO, LARGURA_ARESTA_SELECAO, tuple(c * 0.45 for c in COR_SELECAO))
        for ator in (sel.solido, sel.linhas):
            m = ator.GetMapper()
            m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2.0, -4.0)
            m.SetRelativeCoincidentTopologyLineOffsetParameters(-2.0, -6.0)

    def _aplicar_estado(self, lote: Lote) -> None:
        if lote.solido is None:
            return
        estado = self.estados.get(lote.chave[0], NORMAL)
        visivel = estado != OCULTO
        lote.solido.SetVisibility(visivel)
        lote.linhas.SetVisibility(visivel)
        esmaecido = estado == ESMAECIDO
        lote.solido.GetProperty().SetOpacity(OPACIDADE_ESMAECIDA if esmaecido else 1.0)
        lote.linhas.GetProperty().SetColor(*(COR_ARESTA_ESMAECIDA if esmaecido else COR_ARESTA))

    def _aplicar_corte(self, lote: Lote) -> None:
        for ator in (lote.solido, lote.linhas):
            if ator is None:
                continue
            mapper = ator.GetMapper()
            mapper.RemoveAllClippingPlanes()
            if self._plano is not None:
                mapper.AddClippingPlane(self._plano)
