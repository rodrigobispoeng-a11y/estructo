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

from estructo.cena3d import ESMAECIDO, NORMAL, OCULTO, Camera, Corte, planos_do_corte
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
OPACIDADE_TRANSPARENTE = 0.35
RAIO_ESCOLHA = 5                      # px: tolerância do clique (barra fina entre muitas)


@dataclass
class Lote:
    chave: tuple[str, str]                   # (pavimento_id, tipo)
    prismas: dict[str, object] = field(default_factory=dict)
    solido: object = None                    # vtkActor
    linhas: object = None                    # vtkActor
    sujo: bool = True
    elementos: list[str] = field(default_factory=list)   # elemento_id por índice de prisma (para a seleção, I.4)
    celulas: object = None                   # índice do prisma por triângulo (numpy), para a escolha por ID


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
        self.lote_transparente = Lote(("", "transparente"))
        self.escondidos: frozenset[str] = frozenset()
        self.transparentes: frozenset[str] = frozenset()
        self.cores: dict[str, tuple] = {}
        self._transparente_sujo = False
        self.corte: Corte | None = None
        self._planos: list = []
        self._selecao_suja = False
        self._seletor = None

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
        self._marcar_especiais(prisma.elemento_id)

    def _marcar_especiais(self, elemento_id: str) -> None:
        if elemento_id in self.selecao:
            self._selecao_suja = True
        if elemento_id in self.transparentes:
            self._transparente_sujo = True

    def remover(self, prisma_id: str) -> None:
        chave = self.local.pop(prisma_id, None)
        if chave is None:
            return
        lote = self.lotes[chave]
        p = lote.prismas.pop(prisma_id)
        lote.sujo = True
        self._marcar_especiais(p.elemento_id)

    def definir_selecao(self, ids: frozenset[str]) -> None:
        self.selecao = frozenset(ids)
        self._selecao_suja = True

    def definir_corte(self, corte: Corte | None) -> None:
        """Plano (fica o lado da normal) ou caixa (seis planos para dentro), em todos os mappers."""
        from vtkmodules.vtkCommonDataModel import vtkPlane
        self.corte = corte
        self._planos = []
        for plano in planos_do_corte(corte):
            vp = vtkPlane()
            vp.SetOrigin(*plano.ponto)
            vp.SetNormal(*plano.normal)
            self._planos.append(vp)
        for lote in self._todos_os_lotes():
            self._aplicar_corte(lote)

    def definir_cores(self, cores: dict[str, tuple]) -> None:
        """Cor por elemento (VIS-05): só os lotes com elementos cuja cor mudou são refeitos, com cor por triângulo."""
        antes, self.cores = self.cores, dict(cores)
        mudaram = {i for i in set(antes) | set(self.cores) if antes.get(i) != self.cores.get(i)}
        for lote in self.lotes.values():
            if any(p.elemento_id in mudaram for p in lote.prismas.values()):
                lote.sujo = True
        if self.transparentes & mudaram:
            self._transparente_sujo = True

    def definir_visibilidade(self, escondidos: frozenset[str], transparentes: frozenset[str]) -> None:
        """Ocultar e isolar tiram o elemento do lote dele; transparente vai para um lote à parte. Só os lotes com
        elementos que mudaram são refeitos."""
        escondidos, transparentes = frozenset(escondidos), frozenset(transparentes)
        mudaram = (escondidos ^ self.escondidos) | (transparentes ^ self.transparentes)
        self.escondidos, self.transparentes = escondidos, transparentes
        if not mudaram:
            return
        for lote in self.lotes.values():
            if any(p.elemento_id in mudaram for p in lote.prismas.values()):
                lote.sujo = True
        self._transparente_sujo = True
        if self.selecao & mudaram:
            self._selecao_suja = True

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
        antes, self.estados = self.estados, dict(estados)
        for lote in self.lotes.values():
            if (self.transparentes and antes.get(lote.chave[0], NORMAL) != self.estados.get(lote.chave[0], NORMAL)
                    and any(p.elemento_id in self.transparentes for p in lote.prismas.values())):
                lote.sujo = True                      # transparente entra ou sai do lote do pavimento
            self._aplicar_estado(lote)
        self._selecao_suja = True             # o destaque some junto com o pavimento oculto
        self._transparente_sujo = True

    # --- leitura e desenho -------------------------------------------------------------------
    def camera(self) -> Camera:
        """A câmera como está no VTK (depois da órbita, do pan e do zoom do usuário)."""
        c = self.ren.GetActiveCamera()
        return Camera(tuple(c.GetFocalPoint()), tuple(c.GetPosition()), tuple(c.GetViewUp()),
                      bool(c.GetParallelProjection()), float(np.radians(c.GetViewAngle())),
                      2 * float(c.GetParallelScale()))

    def escolher(self, x: int, y: int, raio: int = RAIO_ESCOLHA) -> str | None:
        """Elemento sob o pixel (x, y) da janela (origem embaixo à esquerda, como no VTK), pelo buffer de IDs
        (`vtkHardwareSelector`): o desenho com uma cor por triângulo respeita o corte, o modo e o ocultar. Sem acerto
        no pixel, procura o mais perto num raio de `raio` px (barra fina entre muitas). Esmaecido não conta (D-27)."""
        from vtkmodules.vtkCommonDataModel import vtkDataObject
        from vtkmodules.vtkRenderingCore import vtkHardwareSelector
        if self.janela is None:
            return None
        self.atualizar()
        largura, altura = self.janela.GetSize()
        if not (0 <= x < largura and 0 <= y < altura):
            return None
        if self._seletor is None:
            self._seletor = vtkHardwareSelector()
            self._seletor.SetFieldAssociation(vtkDataObject.FIELD_ASSOCIATION_CELLS)
        sel = self._seletor
        sel.SetRenderer(self.ren)
        x0, y0 = max(0, x - raio), max(0, y - raio)
        x1, y1 = min(largura - 1, x + raio), min(altura - 1, y + raio)
        sel.SetArea(x0, y0, x1, y1)
        self.ren.ResetCameraClippingRange()
        # o seletor do VTK desenha todo ator visível, pickable ou não: os não escolhíveis (arestas, esmaecidos)
        # ficam fora só durante a captura
        fora = [a for a in self._atores() if a.GetVisibility() and not a.GetPickable()]
        for a in fora:
            a.SetVisibility(False)
        try:
            capturou = sel.CaptureBuffers()
        finally:
            for a in fora:
                a.SetVisibility(True)
        if not capturou:
            return None
        try:
            por_ator = {id(lote.solido): lote for lote in self._todos_os_lotes() if lote.solido is not None}
            pixels = sorted(((px, py) for px in range(x0, x1 + 1) for py in range(y0, y1 + 1)
                             if (px - x) ** 2 + (py - y) ** 2 <= raio * raio),
                            key=lambda q: ((q[0] - x) ** 2 + (q[1] - y) ** 2, q))
            for px, py in pixels:
                achado = self._elemento_no_pixel(sel.GenerateSelection(px, py, px, py), por_ator)
                if achado is not None:
                    return achado
            return None
        finally:
            sel.ClearBuffers()

    def _atores(self):
        return [a for lote in self._todos_os_lotes() for a in (lote.solido, lote.linhas) if a is not None]

    @staticmethod
    def _elemento_no_pixel(selecao, por_ator) -> str | None:
        if selecao is None:
            return None
        for i in range(selecao.GetNumberOfNodes()):
            no = selecao.GetNode(i)
            lote = por_ator.get(id(no.GetProperties().Get(no.PROP())))
            lista = no.GetSelectionList()
            if lote is None or lote.celulas is None or lista is None or lista.GetNumberOfTuples() == 0:
                continue
            celula = int(lista.GetValue(0))
            if 0 <= celula < len(lote.celulas):
                return lote.elementos[int(lote.celulas[celula])]
        return None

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
        if self._transparente_sujo:
            self._montar_transparente()
            self._transparente_sujo = False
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

    def _todos_os_lotes(self):
        return (*self.lotes.values(), self.lote_transparente, self.lote_selecao)

    def _desenhados(self, lote: Lote) -> list:
        """Prismas do lote que entram no desenho normal (sem os escondidos e os transparentes)."""
        normal = self.estados.get(lote.chave[0], NORMAL) == NORMAL    # esmaecido já é translúcido: fica no lote
        return [p for p in lote.prismas.values() if p.elemento_id not in self.escondidos
                and not (normal and p.elemento_id in self.transparentes)]

    def _montar(self, lote: Lote, cor, largura: float = LARGURA_ARESTA, cor_aresta=COR_ARESTA,
                prismas: list | None = None) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        self._tirar(lote)
        prismas = self._desenhados(lote) if prismas is None else prismas
        lote.elementos = [p.elemento_id for p in prismas]
        lote.sujo = False
        if not prismas:
            lote.celulas = None
            return
        m = malha_de_prismas(prismas)
        lote.celulas = m.elemento
        poly = _poly(m.pontos, m.triangulos, "polys")
        ids = numpy_to_vtk(m.elemento.astype(np.int32), deep=True)
        ids.SetName("prisma")
        poly.GetCellData().AddArray(ids)
        ms = vtkPolyDataMapper()
        ms.SetInputData(poly)
        ms.ScalarVisibilityOff()
        if lote is not self.lote_selecao and any(p.elemento_id in self.cores for p in prismas):
            # cor por triângulo (VIS-05): a do elemento, ou a do lote
            tabela = np.array([self.cores.get(p.elemento_id, cor) for p in prismas], dtype=np.float64)
            rgb = numpy_to_vtk(np.ascontiguousarray(np.round(tabela[m.elemento] * 255).astype(np.uint8)), deep=True)
            rgb.SetName("cor")
            poly.GetCellData().SetScalars(rgb)
            ms.ScalarVisibilityOn()
            ms.SetScalarModeToUseCellData()
            ms.SetColorModeToDirectScalars()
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
        linhas.PickableOff()                      # a escolha é pelas faces (IDs por triângulo)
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
                       if p.elemento_id in self.selecao and p.elemento_id not in self.escondidos
                       and self.estados.get(p.pavimento_id, NORMAL) != OCULTO}
        self._montar(sel, COR_SELECAO, LARGURA_ARESTA_SELECAO, tuple(c * 0.45 for c in COR_SELECAO),
                     list(sel.prismas.values()))
        if sel.solido is None:
            return
        sel.solido.PickableOff()       # só realce: o clique vai ao lote do pavimento (o esmaecido não conta, D-27)
        for ator in (sel.solido, sel.linhas):
            m = ator.GetMapper()
            m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2.0, -4.0)
            m.SetRelativeCoincidentTopologyLineOffsetParameters(-2.0, -6.0)

    def _montar_transparente(self) -> None:
        """Elementos transparentes dos pavimentos normais, num lote só (no esmaecido ficam no lote do pavimento)."""
        tr = self.lote_transparente
        tr.prismas = {p.id: p for lote in self.lotes.values() for p in lote.prismas.values()
                      if p.elemento_id in self.transparentes and p.elemento_id not in self.escondidos
                      and self.estados.get(p.pavimento_id, NORMAL) == NORMAL}
        self._montar(tr, COR_PADRAO, prismas=list(tr.prismas.values()))
        if tr.solido is not None:
            tr.solido.GetProperty().SetOpacity(OPACIDADE_TRANSPARENTE)
            tr.linhas.GetProperty().SetColor(*COR_ARESTA_ESMAECIDA)

    def _aplicar_estado(self, lote: Lote) -> None:
        if lote.solido is None:
            return
        estado = self.estados.get(lote.chave[0], NORMAL)
        visivel = estado != OCULTO
        lote.solido.SetVisibility(visivel)
        lote.linhas.SetVisibility(visivel)
        esmaecido = estado == ESMAECIDO
        lote.solido.SetPickable(not esmaecido)       # D-27: o esmaecido é contexto, o clique passa por ele
        lote.solido.GetProperty().SetOpacity(OPACIDADE_ESMAECIDA if esmaecido else 1.0)
        lote.linhas.GetProperty().SetColor(*(COR_ARESTA_ESMAECIDA if esmaecido else COR_ARESTA))

    def _aplicar_corte(self, lote: Lote) -> None:
        for ator in (lote.solido, lote.linhas):
            if ator is None:
                continue
            mapper = ator.GetMapper()
            mapper.RemoveAllClippingPlanes()
            for plano in self._planos:
                mapper.AddClippingPlane(plano)
