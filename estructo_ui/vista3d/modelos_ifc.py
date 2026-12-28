"""IFC das outras disciplinas na vista 3D da estrutura (compatibilização, pedido do Eng. Rodrigo de 27/11/2026).

Cada IFC carregado é uma camada independente (um ator de faces e um de arestas), com o estilo dele (cor, opacidade,
arestas, visível), na mesma origem do edifício. Não entram na escolha por clique (o clique continua escolhendo a
estrutura) e respeitam o corte da vista (plano ou caixa), para ver a interferência por dentro.
"""
from __future__ import annotations

import numpy as np

from estructo.estilo3d import OPACO, pintura
from estructo.modelo.modelos_ifc import ModeloIFC
from estructo_ui.observadores_vtk import fraco
from estructo_ui.vista3d.renderer_vtk import _poly

ANGULO_ARESTA = 30.0               # graus: arestas vivas (as faces trianguladas de superfícies curvas não aparecem)
COR_ARESTA_IFC = (0.25, 0.27, 0.30)
LARGURA_ARESTA_IFC = 1.0


def cor_rgb(cor: str) -> tuple[float, float, float]:
    return tuple(int(cor[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def juntar(malhas) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Vértices, triângulos e a cor (0–1) de cada vértice de todas as malhas de um IFC, numa malha só."""
    if not malhas:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), np.zeros((0, 3))
    vs, ts, cs, base = [], [], [], 0
    for m in malhas:
        vs.append(m.vertices)
        ts.append(m.triangulos + base)
        cs.append(np.tile(m.cor if m.cor is not None else (0.8, 0.8, 0.8), (len(m.vertices), 1)))
        base += len(m.vertices)
    return np.vstack(vs), np.vstack(ts), np.vstack(cs)


class CamadaIFC:
    """Os IFC das disciplinas de uma vista: `definir([(ModeloIFC, malhas), …])` monta só o que mudou."""

    def __init__(self, renderer) -> None:
        self.renderer = renderer
        self.atores: dict[str, tuple] = {}          # id do modelo → (faces, arestas)
        self.malhas: dict[str, list] = {}           # id do modelo → malhas (na ordem das células)
        self.celulas: dict[str, np.ndarray] = {}    # id do modelo → índice da malha de cada triângulo
        self.destaque: tuple | None = None          # (id do modelo, índice da malha) selecionado
        self._atores_destaque: list = []
        self._planos_aplicados: list = []
        self.fator = 1.0                            # transparência de todos os modelos (fatia 2, 28/11/2026)
        self.exibicao = OPACO                       # estilo de exibição da vista
        self.opacidades: dict[str, float] = {}      # id do modelo → opacidade do estilo
        self._mostrados: dict[str, tuple] = {}      # id do modelo → (à mostra, com arestas)
        self._montados: dict[str, tuple] = {}       # id do modelo → (malhas, cor) do ator montado
        self._observador = renderer.ren.AddObserver("StartEvent", fraco(self._seguir_corte, com_args=False))

    def definir(self, itens: list[tuple[ModeloIFC, list]]) -> None:
        ficam = {m.id for m, _malhas in itens}
        for mid in [i for i in self.atores if i not in ficam]:
            self._tirar(mid)
        for modelo, malhas in itens:
            de_onde = (malhas, modelo.cor)          # as mesmas malhas (o próprio objeto) e a mesma cor: ator aproveitado
            antes = self._montados.get(modelo.id)
            if antes is not None and antes[0] is not malhas and self.destaque and self.destaque[0] == modelo.id:
                self.destaque = None                # o arquivo mudou: a peça de mesmo número pode ser outra, ou não existir
            if antes is None or antes[0] is not malhas or antes[1] != modelo.cor:
                self._tirar(modelo.id)
                self.atores[modelo.id] = self._montar(modelo, malhas)
                self.malhas[modelo.id] = list(malhas)
                self.celulas[modelo.id] = np.repeat(np.arange(len(malhas)), [len(m.triangulos) for m in malhas])
                self._montados[modelo.id] = de_onde
            self.opacidades[modelo.id] = float(modelo.opacidade)
            self._mostrados[modelo.id] = (bool(modelo.visivel and modelo.opacidade > 0), bool(modelo.arestas))
            self._pintar(modelo.id)
        if self.destaque is not None and self.destaque[0] not in self.atores:
            self.destaque = None
        self.destacar(self.destaque)
        self._planos_aplicados = None               # os atores novos ainda não têm o corte da vista
        self._seguir_corte()

    def _montar(self, modelo: ModeloIFC, malhas) -> tuple:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkFiltersCore import vtkFeatureEdges, vtkPolyDataNormals
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        v, t, c = juntar(malhas)
        poly = _poly(v, t, "polys")
        if not modelo.cor and len(c):           # cores do próprio IFC, por elemento
            cores = numpy_to_vtk(np.ascontiguousarray(np.clip(c * 255, 0, 255), dtype=np.uint8), deep=True)
            cores.SetName("cores")
            poly.GetPointData().SetScalars(cores)
        normais = vtkPolyDataNormals()
        normais.SetInputData(poly)
        normais.SetFeatureAngle(ANGULO_ARESTA)
        normais.SplittingOn()
        normais.ConsistencyOff()
        mapper = vtkPolyDataMapper()
        mapper.SetInputConnection(normais.GetOutputPort())
        mapper.SetScalarVisibility(not modelo.cor)
        faces = vtkActor()
        faces.SetMapper(mapper)
        faces.SetPickable(False)
        pr = faces.GetProperty()
        if modelo.cor:
            pr.SetColor(*cor_rgb(modelo.cor))
        pr.SetAmbient(0.30)
        pr.SetDiffuse(0.75)
        pr.SetSpecular(0.0)
        pr.BackfaceCullingOff()
        bordas = vtkFeatureEdges()
        bordas.SetInputData(poly)
        bordas.SetFeatureAngle(ANGULO_ARESTA)
        bordas.FeatureEdgesOn()
        bordas.BoundaryEdgesOn()
        bordas.NonManifoldEdgesOff()
        bordas.ManifoldEdgesOff()
        bordas.ColoringOff()
        m2 = vtkPolyDataMapper()
        m2.SetInputConnection(bordas.GetOutputPort())
        m2.ScalarVisibilityOff()
        arestas = vtkActor()
        arestas.SetMapper(m2)
        arestas.SetPickable(False)
        pa = arestas.GetProperty()
        pa.SetColor(*COR_ARESTA_IFC)
        pa.SetLineWidth(LARGURA_ARESTA_IFC)
        pa.LightingOff()
        self.renderer.ren.AddActor(faces)
        self.renderer.ren.AddActor(arestas)
        return faces, arestas

    def definir_fator(self, fator: float) -> None:
        """Opacidade de todos os IFC vezes `fator` (o «Ajustar transparência» do Trimble vale para todos os modelos)."""
        self.fator = float(fator)
        for mid in self.atores:
            self._pintar(mid)

    def definir_exibicao(self, exibicao: str) -> None:
        """O IFC das disciplinas acompanha o estilo da vista (nele nada é ligação nossa: no «só ligações» fica transparente)."""
        self.exibicao = exibicao
        for mid in self.atores:
            self._pintar(mid)

    def _pintar(self, mid: str) -> None:
        faces, arestas = self.atores[mid]
        face, aresta = pintura(self.exibicao, "")
        visivel, com_arestas = self._mostrados.get(mid, (True, True))
        o = self.opacidades.get(mid, 1.0) * self.fator
        faces.SetVisibility(bool(visivel and face))
        faces.GetProperty().SetOpacity(o * (face or 1.0))
        arestas.SetVisibility(visivel and (com_arestas or not face))
        arestas.GetProperty().SetOpacity(min(1.0, o + 0.2) * aresta)

    def escolher(self, x: int, y: int):
        """(id do modelo, índice da malha, ponto) do elemento de IFC visível sob o pixel; None no vazio."""
        achado = self._escolher(x, y)
        return achado[:3] if achado is not None else None

    def face(self, x: int, y: int):
        """(ponto, normal) da face de IFC visível sob o pixel (plano de corte pela face); None no vazio."""
        achado = self._escolher(x, y)
        return achado[2:] if achado is not None else None

    def _escolher(self, x: int, y: int):
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        visiveis = {mid: f for mid, (f, _a) in self.atores.items() if self._mostrados.get(mid, (True, True))[0]}
        if not visiveis:
            return None
        picker = vtkCellPicker()
        picker.SetTolerance(0.0005)
        picker.PickFromListOn()
        sem_faces = [f for f in visiveis.values() if not f.GetVisibility()]     # wireframe: voltam só durante a leitura
        for f in visiveis.values():
            f.SetPickable(True)
            f.SetVisibility(True)
            picker.AddPickList(f)
        try:
            achou = picker.Pick(x, y, 0.0, self.renderer.ren) and picker.GetCellId() >= 0
        finally:
            for f in visiveis.values():
                f.SetPickable(False)
            for f in sem_faces:
                f.SetVisibility(False)
        if not achou:
            return None
        ator = picker.GetActor()
        mid = next((m for m, f in visiveis.items() if f is ator), None)
        if mid is None:
            return None
        celula = picker.GetCellId()
        if celula >= len(self.celulas[mid]):
            return None
        return mid, int(self.celulas[mid][celula]), tuple(picker.GetPickPosition()), tuple(picker.GetPickNormal())

    def malha(self, escolha):
        return self.malhas[escolha[0]][escolha[1]] if escolha and escolha[0] in self.malhas else None

    def destacar(self, escolha) -> None:
        """Seleção de um elemento de IFC no estilo da seleção do Trimble: face areia por cima e contorno ouro."""
        from vtkmodules.vtkFiltersCore import vtkFeatureEdges
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper

        from estructo_ui.vista3d.renderer_vtk import COR_SELECAO_CONTORNO, COR_SELECAO_FACE
        for ator in self._atores_destaque:
            self.renderer.ren.RemoveActor(ator)
        self._atores_destaque = []
        self.destaque = escolha
        m = self.malha(escolha)
        if m is None:
            self.destaque = None
            return
        poly = _poly(m.vertices, m.triangulos, "polys")
        mf = vtkPolyDataMapper()
        mf.SetInputData(poly)
        mf.SetResolveCoincidentTopologyToPolygonOffset()
        mf.SetRelativeCoincidentTopologyPolygonOffsetParameters(-2, -2)
        faces = vtkActor()
        faces.SetMapper(mf)
        faces.SetPickable(False)
        faces.GetProperty().SetColor(*COR_SELECAO_FACE)
        faces.GetProperty().SetAmbient(0.45)
        bordas = vtkFeatureEdges()
        bordas.SetInputData(poly)
        bordas.SetFeatureAngle(ANGULO_ARESTA)
        bordas.BoundaryEdgesOn()
        bordas.FeatureEdgesOn()
        bordas.NonManifoldEdgesOff()
        bordas.ManifoldEdgesOff()
        bordas.ColoringOff()
        ml = vtkPolyDataMapper()
        ml.SetInputConnection(bordas.GetOutputPort())
        ml.SetRelativeCoincidentTopologyLineOffsetParameters(-3, -3)
        contorno = vtkActor()
        contorno.SetMapper(ml)
        contorno.SetPickable(False)
        pc = contorno.GetProperty()
        pc.SetColor(*COR_SELECAO_CONTORNO)
        pc.SetLineWidth(3.0)
        pc.LightingOff()
        for ator in (faces, contorno):
            for plano in self._planos_aplicados:
                ator.GetMapper().AddClippingPlane(plano)
            self.renderer.ren.AddActor(ator)
            self._atores_destaque.append(ator)

    def _seguir_corte(self) -> None:
        planos = list(getattr(self.renderer, "_planos", []) or [])
        if planos == self._planos_aplicados:
            return
        for ator in (*[a for par in self.atores.values() for a in par], *self._atores_destaque):
            if True:
                mapper = ator.GetMapper()
                mapper.RemoveAllClippingPlanes()
                for plano in planos:
                    mapper.AddClippingPlane(plano)
        self._planos_aplicados = planos

    def _tirar(self, mid: str) -> None:
        for ator in self.atores.pop(mid, ()):
            self.renderer.ren.RemoveActor(ator)
        for guardado in (self.malhas, self.celulas, self.opacidades, self._mostrados, self._montados):
            guardado.pop(mid, None)

    def limpar(self) -> None:
        for mid in list(self.atores):
            self._tirar(mid)
        for ator in self._atores_destaque:
            self.renderer.ren.RemoveActor(ator)
        self._atores_destaque = []

    def remover(self) -> None:
        self.limpar()
        if self._observador is not None:
            self.renderer.ren.RemoveObserver(self._observador)
            self._observador = None
