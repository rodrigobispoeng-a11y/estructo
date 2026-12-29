"""Os símbolos de solda no 3D principal (MET.41): o + de tamanho fixo na tela, no centro de gravidade do conjunto.

Desenhados por cima do modelo, em coordenadas da tela, refeitas a cada quadro: um ator só, por mais conjuntos que o edifício tenha.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtGui import QColor

from estructo.aplicacoes import simbolos_de_solda as ss
from estructo.estilo3d import UNIFILAR
from estructo.modelo import layers_modelo as lm
from estructo_ui.tema import CORES

COR = lm.POR_CHAVE["soldas"].cor
BRACO_PX, MEIA_PX, CONTORNO_PX = 8.0, 1.4, 1.5
MEXEM = {"SoldaMetalica", "LigacaoMetalica", "ChapaMetalica", "BarraMetalica", "Pilar", "Viga", "Pavimento"}
PERTO_PX = 15.0                                       # px por metro a partir dos quais os símbolos aparecem; os escolhidos, sempre


class SimbolosNo3D:
    def __init__(self, vista) -> None:
        self.vista = vista
        self.marcas: list[ss.MarcaDeSolda] = []
        self._edificio, self._velhos, self._mostrados = None, True, []
        self._ator = self._dados = None

    # --- o que aparece ------------------------------------------------------------------------------------------------------
    def mudou(self, diferenca=None) -> None:
        """O modelo mudou; a conta fica para quando a vista desenhar, e só se a mudança pode mexer num símbolo."""
        self._velhos = self._velhos or diferenca is None or any(
            x.tipo in MEXEM for x in (*diferenca.criados, *diferenca.alterados, *diferenca.apagados))

    def atualizar(self) -> None:
        """Antes do quadro: quais símbolos têm pelo menos duas peças no desenho."""
        cena = self.vista.cena
        if self._velhos or cena.edificio is not self._edificio:
            self._edificio, self._velhos = cena.edificio, False
            self.marcas = ss.marcas(cena.edificio) if cena.edificio is not None else []
        self._mostrados = []
        if self.marcas and cena.exibicao != UNIFILAR:                # IU.EX3: sem as ligações
            layers = cena.layers_de(cena.edificio) if cena.layers_de is not None else None
            if layers is None or layers.ligado("soldas"):
                fora = self.vista.renderer.escondidos
                ids = {p.elemento_id for lote in self.vista.renderer.lotes.values() for p in lote.prismas.values()}
                self._mostrados = [m for m in self.marcas if sum(i in ids and i not in fora for i in m.pecas) > 1]
        if self._ator is None and self._mostrados:
            self._montar()

    def _montar(self) -> None:
        from vtkmodules.vtkCommonDataModel import vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D
        self._dados, mapper, self._ator = vtkPolyData(), vtkPolyDataMapper2D(), vtkActor2D()
        mapper.SetInputData(self._dados)
        mapper.SetScalarModeToUseCellData()
        self._ator.SetMapper(mapper)
        self._ator.PickableOff()
        ren = self.vista.renderer.camada_de_cima() or self.vista.renderer.ren          # por cima do contorno da seleção
        ren.AddViewProp(self._ator)
        ren.AddObserver("StartEvent", lambda *_: self._no_quadro())

    # --- a tela -------------------------------------------------------------------------------------------------------------
    def projetar(self, pontos) -> tuple[np.ndarray, np.ndarray]:
        """(n × 2, px do VTK; px por metro em cada ponto, 0 atrás da câmera)."""
        ren = self.vista.renderer.ren
        largura, altura = ren.GetSize()
        camera = ren.GetActiveCamera()
        m = camera.GetCompositeProjectionTransformMatrix(ren.GetTiledAspectRatio(), -1.0, 1.0)
        M = np.array([[m.GetElement(i, k) for k in range(4)] for i in range(4)])
        p = np.column_stack([np.asarray(pontos, float).reshape(-1, 3), np.ones(len(pontos))])
        a, b = p @ M.T, (p + (*camera.GetViewUp(), 0.0)) @ M.T
        w = np.where(a[:, 3] > 1e-9, a[:, 3], np.nan)
        meio = np.array([largura, altura]) / 2.0
        q = (a[:, :2] / w[:, None] + 1.0) * meio
        escala = np.hypot(*((b[:, :2] / np.where(b[:, 3] > 1e-9, b[:, 3], np.nan)[:, None] + 1.0) * meio - q).T)
        return np.nan_to_num(q, nan=-1e6), np.nan_to_num(escala)

    def _na_vista(self) -> list[tuple[ss.MarcaDeSolda, tuple[float, float]]]:
        if not self._mostrados:
            return []
        q, escala = self.projetar([m.ponto for m in self._mostrados])
        largura, altura = self.vista.renderer.ren.GetSize()
        planos, pedida = self.vista.renderer._planos, self.vista._pedida  # noqa: SLF001
        return [(m, (float(x), float(y))) for m, (x, y), e in zip(self._mostrados, q, escala)
                if -20 <= x <= largura + 20 and -20 <= y <= altura + 20 and (e >= PERTO_PX or m.soldas & pedida)
                and all(plano.EvaluateFunction(m.ponto) >= -1e-6 for plano in planos)]

    def _no_quadro(self) -> None:
        from vtkmodules.util.numpy_support import numpy_to_vtk
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray
        formas: list[tuple[list, str]] = []                          # polígonos em px, e a cor
        pedida = self.vista._pedida  # noqa: SLF001
        for m, c in self._na_vista():
            escolhido = bool(m.soldas & pedida)
            formas += _mais(c, CORES.selecao_vista if escolhido else COR, BRACO_PX + 3.0 * escolhido, m.obra)
        pontos, celulas = vtkPoints(), vtkCellArray()
        for poligono, _cor in formas:
            celulas.InsertNextCell(len(poligono))
            for x, y in poligono:
                celulas.InsertCellPoint(pontos.InsertNextPoint(float(x), float(y), 0.0))
        self._dados.SetPoints(pontos)
        self._dados.SetPolys(celulas)
        cores = np.array([QColor(cor).getRgb()[:3] for _p, cor in formas], dtype=np.uint8).reshape(-1, 3)
        self._dados.GetCellData().SetScalars(numpy_to_vtk(cores, deep=True))
        self._dados.Modified()

    # --- o clique -----------------------------------------------------------------------------------------------------------
    def no_pixel(self, x: int, y: int) -> ss.MarcaDeSolda | None:
        onde = {m.id: q for m, q in self._na_vista()}
        return ss.na_tela([m for m in self._mostrados if m.id in onde], lambda p, lugares={m.ponto: onde[m.id] for m in self._mostrados if m.id in onde}: lugares[p],
                          (x, y), ss.RAIO_PX * self.vista.devicePixelRatioF())


def _mais(c, cor: str, braco: float, obra: bool = False) -> list[tuple[list, str]]:
    x, y = c

    def barra(a: float, b: float) -> list:
        return [(x - a, y - b), (x + a, y - b), (x + a, y + b), (x - a, y + b)]
    k, m = CONTORNO_PX, MEIA_PX
    saida = [(barra(braco + k, m + k), CORES.fundo_vista), (barra(m + k, braco + k), CORES.fundo_vista), (barra(braco, m), cor), (barra(m, braco), cor)]
    if obra:                                          # a bandeira da solda de obra
        t = y + braco
        saida += [([(x - 0.8, t), (x + 0.8, t), (x + 0.8, t + 11), (x - 0.8, t + 11)], cor), ([(x, t + 3), (x + 9, t + 7), (x, t + 11)], cor)]
    return saida
