"""MF.3: vista da calculadora de elementos finitos (VTK): o plano de trabalho em projeção paralela, onde se desenha, e a
vista 3D livre. A mesma classe serve às duas; o que se vê vem de `cena`.

Fluidez: a cena são poucos atores com geometria única (nenhum ator por elemento); o movimento do mouse só mexe na câmera,
no marcador de captura ou na linha de prévia; a captura e a seleção são contas do numpy sobre os pontos já projetados; e
os pedidos de desenho do mesmo ciclo de eventos viram um só (`pedir_desenho`).

Mouse: esquerdo usa a ferramenta (na vista 3D, arrastar gira); botão do meio ou direito arrastado desloca; a roda aproxima
no ponto do cursor. Sem OpenGL (testes) a janela desenha fora da tela e os gestos entram por `apertar`, `mover` e `soltar`.
"""
from __future__ import annotations

import math
import weakref

import numpy as np
import vtkmodules.vtkRenderingFreeType  # noqa: F401
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
from vtkmodules.util.numpy_support import numpy_to_vtk
from vtkmodules.vtkCommonCore import vtkLookupTable
from vtkmodules.vtkRenderingCore import vtkActor, vtkActor2D, vtkPolyDataMapper, vtkRenderer, vtkRenderWindow
from vtkmodules.vtkRenderingLabel import vtkLabeledDataMapper

from estructo.mef import analise as an
from estructo.mef import modelo as mo
from estructo.unidades import formatar_numero
from estructo_ui.blocos.campo_tensoes import _arco_iris
from estructo_ui.blocos.vista3d_bloco import _tela_tem_opengl
from estructo_ui.mef import cena
from estructo_ui.observadores_vtk import soltar_na_destruicao

PLANO, LIVRE = "plano", "livre"
FAIXAS = 12
CAPTURA_PX, ESCOLHA_PX, ARRASTO_PX = 12, 8, 4
# ferramentas: cada uma pede um número de pontos (0 = até fechar com o botão direito, duplo clique ou Enter)
FERRAMENTAS = {"selecionar": None, "ponto": 1, "barra": 2, "area_ret": 2, "area": 0, "abertura_ret": 2, "abertura": 0,
               "vinculo_linha": 2, "carga_linha": 2, "agua_linha": 2, "armadura": 2}
COR_BARRA, COR_AREA, COR_BORDA = (0.55, 0.78, 0.98), (0.42, 0.58, 0.72), (0.78, 0.86, 0.93)
COR_ABERTURA, COR_SELECAO, COR_VINCULO = (0.65, 0.65, 0.65), (1.0, 0.62, 0.15), (0.45, 0.85, 0.50)
COR_CARGA, COR_TEXTO, COR_GRADE = (0.98, 0.80, 0.35), (0.93, 0.94, 0.95), (0.42, 0.46, 0.50)
AZUL, VERMELHO = (0.35, 0.62, 1.0), (1.0, 0.42, 0.36)
COR_ACO = (0.96, 0.45, 0.32)


def _letra(tp, tamanho: int = 13, cor=COR_TEXTO) -> None:
    """Letra dos textos das vistas: a embutida do VTK, que tem os acentos mas não as letras gregas."""
    tp.SetFontFamilyToArial()
    tp.SetFontSize(tamanho)
    tp.SetColor(*cor)
    tp.BoldOff()
    tp.ItalicOff()
    tp.ShadowOff()


def _grandeza(t: str) -> float:
    """Valor absoluto do número de um texto (0 se não houver), para escolher o que fica quando não cabem todos."""
    try:
        return abs(float(t.split()[-1].replace(".", "").replace(",", ".")))
    except (ValueError, IndexError):
        return 0.0


class VistaMEF(QWidget):
    pontosDefinidos = Signal(str, object)          # ferramenta, lista de pontos (x, y, z)
    selecaoPedida = Signal(object, bool)           # {("ponto" | "barra" | "area" | "solido", id) | ("face", (sólido, face))}, somar
    cursorMudou = Signal(str)
    leituraPedida = Signal(object)                 # ponto do resultado sob o clique (dict) ou None

    def __init__(self, modo: str = PLANO, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        self.na_tela = _tela_tem_opengl()
        if self.na_tela:
            import vtkmodules.qt
            vtkmodules.qt.PyQtImpl = "PySide6"
            from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
            from vtkmodules.vtkInteractionStyle import vtkInteractorStyleUser
            self.interator = QVTKRenderWindowInteractor(self)
            self.janela = self.interator.GetRenderWindow()
            self.janela.SetMultiSamples(4)
            self.interator.SetInteractorStyle(vtkInteractorStyleUser())
            coluna.addWidget(self.interator, 1)
        else:
            self.interator = None
            self.janela = vtkRenderWindow()
            self.janela.SetOffScreenRendering(1)
            self.janela.SetSize(900, 640)
            aviso = QLabel("Vista sem OpenGL nesta tela (desenho fora da tela)")
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            coluna.addWidget(aviso, 1)
        self.ren = vtkRenderer()
        self.ren.SetBackground(0.17, 0.19, 0.22)
        self.ren.SetBackground2(0.30, 0.33, 0.37)
        self.ren.GradientBackgroundOn()
        self.janela.AddRenderer(self.ren)
        self.modo = modo
        # plano de trabalho: eixo fixo (0 = X, 1 = Y, 2 = Z) e a cota dele
        self.eixo_plano, self.cota = 1, 0.0
        self.passo = 0.5                                      # m, grade de captura (0 = sem grade)
        self.fechada = False
        self.ferramenta = "selecionar"
        self.pontos: list[np.ndarray] = []                    # cliques da ferramenta em curso
        self.modelo: mo.Modelo | None = None
        self.resultado: an.Resultado | None = None
        self.selecao: set[tuple[str, int]] = set()
        self.por_face = False                                 # o clique num sólido escolhe a face, não o sólido
        self._xyz = np.zeros((0, 3))
        self._faces, self._tri = [], cena.triangulos([])      # faces dos sólidos e os triângulos delas
        self._atores: dict[str, vtkActor | vtkActor2D] = {}
        self._campo: tuple | None = None
        self._legenda_atores: list = []
        self._ocultas: frozenset[int] = frozenset()
        self._gesto: tuple | None = None                      # (botão, x, y iniciais, x, y últimos, arrastou)
        self._cursor: np.ndarray | None = None
        self._escritos: dict[str, tuple[np.ndarray, list[str]]] = {}      # todos os textos de cada camada
        self._saem_de: dict[str, np.ndarray] = {}             # por camada de textos fixos, o ponto de que cada um se afasta
        self._ficaram: dict[str, list[int]] = {}              # por camada, quais dos escritos estão na tela, na ordem do ator
        self._arrumado: np.ndarray | None = None              # câmera da última escolha dos textos que cabem
        self._descanso = QTimer(self)
        self._descanso.setSingleShot(True)
        self._descanso.setInterval(120)
        self._descanso.timeout.connect(self._arrumar_e_desenhar)
        self.desenhos = 0                                     # contagem, para medir e testar
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.desenhar)
        self.cubo_navegacao = None
        if modo == LIVRE:
            from estructo_ui.vista3d.cubo_navegacao import CuboNavegacao
            self.cubo_navegacao = CuboNavegacao(self.janela, self.ren, self.interator, widget=self.interator or self,
                                                enquadrar=self.enquadrar)
        else:
            self.ren.GetActiveCamera().ParallelProjectionOn()
        if self.interator is not None:
            self._ligar()
        self.vista_inicial()

    # ------------------------------------------------------------------ desenho
    def pedir_desenho(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def desenhar(self) -> None:
        self._timer.stop()
        if self.fechada:
            return
        self.desenhos += 1
        self._profundidade()
        e = self._fatia()
        if e:                                                 # só o que está no plano de trabalho
            cam = self.ren.GetActiveCamera()
            d = abs(cam.GetPosition()[self.eixo_plano] - self.cota)
            cam.SetClippingRange(max(d - e, 1e-3), d + e)
        if self._arrumado is None:
            self._arrumar_textos()
        elif self._escritos and not np.array_equal(self._arrumado, self._matriz()):
            self._descanso.start()                            # a câmera anda: os textos se rearrumam quando ela para
        self.janela.Render()

    def _profundidade(self) -> None:
        """O alcance da câmera, com tudo o que se vê dentro."""
        self.ren.ResetCameraClippingRange()

    TEXTOS_FIXOS: tuple[str, ...] = ()
    ORDEM_TEXTOS = ("eixos_t", "extremos_t", "diagrama_t", "reacoes_t", "cargas_t", "rotulos")

    def _arrumar_e_desenhar(self) -> None:
        self._arrumado = None
        self.pedir_desenho()

    def _arrumar_textos(self) -> None:
        """Só ficam os textos que não caem em cima de outro, os maiores valores primeiro; aproximando, aparecem os
        demais. Os das camadas `TEXTOS_FIXOS` nunca somem: ficam para fora do ponto
        de `_saem_de`, cabem na largura da janela e sobem ou descem até um lugar livre."""
        self._arrumado = self._matriz()
        w, h = self.janela.GetSize()
        q = 4                                                 # pixels por célula do mapa de ocupação
        mapa = np.zeros((h // q + 2, w // q + 2), bool)
        for nome in self.ORDEM_TEXTOS:
            a = self._atores.get(nome)
            if a is None or nome not in self._escritos or not a.GetVisibility():
                continue
            p, t = self._escritos[nome]
            x = (self.na_janela(p) / q).astype(int)
            alto = math.ceil(a.GetMapper().GetLabelTextProperty().GetFontSize() / q)
            self._ficaram[nome] = fica = []
            p = p.copy()
            for k in sorted(range(len(t)), key=lambda k: -_grandeza(t[k])):
                i, j = x[k, 1], x[k, 0]
                if i < 0 or j < 0 or i >= mapa.shape[0] or j >= mapa.shape[1]:
                    continue
                largo = math.ceil(7.2 * len(t[k]) / q)
                caixa = mapa[i:i + alto, j:j + largo]
                if nome in self.TEXTOS_FIXOS:
                    if nome in self._saem_de and self.na_janela(self._saem_de[nome][k])[0, 0] > q * j + 40:
                        j -= largo
                    j = max(0, min(j, w // q - largo))
                    passos = sorted(range(max(-8, -(i // (alto + 1))), 9), key=abs)
                    n = next((n for n in passos if not mapa[i + n * (alto + 1):i + n * (alto + 1) + alto, j:j + largo].any()), 0)
                    p[k] = self._mover_na_tela(p[k], q * (j - x[k, 0]), q * n * (alto + 1))
                    mapa[i + n * (alto + 1):i + n * (alto + 1) + alto, j:j + largo] = True
                    fica.append(k)
                elif not caixa.any():
                    caixa[:] = True
                    fica.append(k)
            a.GetMapper().SetInputData(cena.poli_textos(p[fica], [t[k] for k in fica]))

    def _mover_na_tela(self, p: np.ndarray, dx: float, dy: float) -> np.ndarray:
        """O ponto levado `dx` pixels para a direita e `dy` para cima, na mesma profundidade."""
        if not dx and not dy:
            return p
        cam = self.ren.GetActiveCamera()
        cam.OrthogonalizeViewUp()
        cima = np.array(cam.GetViewUp())
        passo = 1e-3 * max(cam.GetDistance(), 1e-6)
        direita = np.cross(np.array(cam.GetDirectionOfProjection()), cima)
        a, b, c = self.na_janela(np.array([p, p + passo * direita, p + passo * cima]))
        return p + passo * np.linalg.solve(np.column_stack([b - a, c - a]), (dx, dy)) @ np.array([direita, cima])

    def _fatia(self) -> float:
        """Meia espessura da fatia que a vista do plano mostra no modelo 3D (0 = tudo): como nas vistas planas do SAP2000,
        o pavimento ou o pórtico do plano, sem os outros por trás. Com deformada, a folga dela."""
        if self.modo != PLANO or self.modelo is None or self.modelo.tipo != mo.ESPACIAL:
            return 0.0
        return max(0.07 * cena.tamanho(self.modelo) if self.resultado is not None else 0.0, 0.02)

    def _no_plano(self, p: np.ndarray) -> np.ndarray:
        e = self._fatia()
        return np.abs(p[:, self.eixo_plano] - self.cota) <= max(e, 1e-3) if e else np.ones(len(p), bool)

    def _ator(self, nome: str, pd, cor=(1, 1, 1), largura: float = 1.0, opacidade: float = 1.0, luz: bool = False,
              frente: bool = False, ponto: float = 0.0):
        """Cria ou atualiza o ator da camada `nome` com a geometria `pd`."""
        a = self._atores.get(nome)
        if a is None:
            m = vtkPolyDataMapper()
            m.ScalarVisibilityOff()
            a = vtkActor()
            a.SetMapper(m)
            a.PickableOff()
            pr = a.GetProperty()
            pr.SetLighting(luz)
            if luz:
                pr.SetAmbient(0.45)
                pr.SetDiffuse(0.6)
            if ponto:
                pr.SetPointSize(ponto)
                pr.RenderPointsAsSpheresOn()
            if frente:                                        # linhas e símbolos por cima das faces do mesmo plano
                m.SetResolveCoincidentTopologyToPolygonOffset()
                m.SetRelativeCoincidentTopologyLineOffsetParameters(-1.0, -4.0)
                m.SetRelativeCoincidentTopologyPolygonOffsetParameters(-1.0, -4.0)
                m.SetRelativeCoincidentTopologyPointOffsetParameter(-8.0)
            self._atores[nome] = a
            self.ren.AddViewProp(a)
        if frente and self.modo == PLANO:                     # de frente, 1 cm à frente das faces basta e não pisca
            a.SetPosition(*{0: (0.01, 0, 0), 1: (0, -0.01, 0), 2: (0, 0, 0.01)}[self.eixo_plano])
        a.GetMapper().SetInputData(pd)
        a.GetProperty().SetColor(*cor)
        a.GetProperty().SetLineWidth(largura)
        a.GetProperty().SetOpacity(opacidade)
        a.SetVisibility(pd.GetNumberOfCells() > 0)
        return a

    def _textos(self, nome: str, textos: cena.Textos, cor=COR_TEXTO, tamanho: int = 13):
        p, t = textos
        if self._fatia() and len(p):                          # os textos não passam pelo recorte da câmera
            ok = self._no_plano(p)
            p, t = p[ok], [x for x, v in zip(t, ok) if v]
        pd = cena.poli_textos(p, t)
        a = self._atores.get(nome)
        if a is None:
            m = vtkLabeledDataMapper()
            m.SetLabelModeToLabelFieldData()
            m.SetFieldDataName("texto")
            _letra(m.GetLabelTextProperty(), tamanho, cor)
            a = vtkActor2D()
            a.SetMapper(m)
            self._atores[nome] = a
            self.ren.AddViewProp(a)
        a.GetMapper().SetInputData(pd)
        a.SetVisibility(pd.GetNumberOfPoints() > 0)
        self._escritos[nome] = (np.asarray(p, float).reshape(-1, 3), list(t))
        self._ficaram[nome] = []                              # até a próxima arrumação
        self._arrumado = None
        return a

    def ocultar(self, *nomes: str) -> None:
        for n in nomes:
            if n in self._atores:
                self._arrumado = None
                self._atores[n].VisibilityOff()

    # ------------------------------------------------------------------ modelo
    def mostrar_modelo(self, m: mo.Modelo, caso: str | None, camadas: set[str], texto) -> None:
        """`camadas`: "vinculos", "cargas", "numeros_pontos", "numeros_barras", "numeros_areas",
        "armaduras"."""
        self.modelo = m
        self._xyz = np.array([p.xyz for p in m.pontos] or np.zeros((0, 3)), float)
        self._faces = cena.faces_dos_solidos(m)
        self._tri = cena.triangulos(self._faces)
        self._limpar_resultado()
        self.resultado = None
        s = self._tamanho_simbolo()
        self._ator("areas", cena.areas(m), COR_AREA, opacidade=0.55)
        self._ator("solidos", cena.faces_cheias(self._tri[0]), COR_AREA, opacidade=0.55, luz=self.modo == LIVRE)
        self._ator("bordas_s", cena.bordas_dos_solidos(self._faces), COR_BORDA, 1.4, frente=True)
        self._ator("bordas", cena.bordas(m), COR_BORDA, 1.4, frente=True)
        self._ator("aberturas", cena.bordas(m, True), COR_ABERTURA, 1.4, frente=True)
        self._ator("barras", cena.barras(m), COR_BARRA, 3.0, frente=True)
        self._ator("rotulas", cena.rotulas(m, 0.35 * s), COR_BARRA, frente=True, ponto=8)
        self._ator("pontos", cena.pontos(m), COR_TEXTO, frente=True, ponto=6)
        if "armaduras" in camadas:
            self._ator("armaduras", cena.armaduras(m), COR_ACO, 2.0, frente=True)
        else:
            self.ocultar("armaduras", "sel_armaduras")
        self._vinculos_e_cargas(m, caso, camadas, texto, s)
        self.realcar(self.selecao)
        self._grade()
        self.pedir_desenho()

    def _tamanho_simbolo(self) -> float:
        return 0.045 * cena.tamanho(self.modelo) if self.modelo else 0.2

    def _vinculos_e_cargas(self, m, caso, camadas, texto, s) -> None:
        if "vinculos" in camadas:
            ap, molas = cena.vinculos(m, s)
            self._ator("vinculos", ap, COR_VINCULO, 1.6, luz=self.modo == LIVRE)
            self._ator("molas", molas, COR_VINCULO, 1.6)
        else:
            self.ocultar("vinculos", "molas")
        if "cargas" in camadas and caso:
            g, t = cena.cargas(m, caso, 2.6 * s, texto)
            self._ator("cargas", g, COR_CARGA, 1.4, frente=True)
            self._textos("cargas_t", t, COR_CARGA)
        else:
            self.ocultar("cargas", "cargas_t")
        self._textos("rotulos", cena.rotulos(m, {q for q in ("pontos", "barras", "areas") if f"numeros_{q}" in camadas}))

    def realcar(self, selecao: set[tuple[str, int]]) -> None:
        self.selecao = set(selecao)
        m = self.modelo
        if m is None:
            return
        por = {t: {k for q, k in selecao if q == t} for t in ("ponto", "barra", "area")}
        self._ator("sel_barras", cena.barras(m, por["barra"]), COR_SELECAO, 5.0, frente=True)
        self._ator("sel_areas", cena.areas(m, por["area"]), COR_SELECAO, opacidade=0.45, frente=True)
        k = [i for i, f in enumerate(self._faces) if ("solido", f[0]) in selecao or ("face", f[:2]) in selecao]
        self._ator("sel_solidos", cena.faces_cheias(self._tri[0][np.isin(self._tri[1], k)]), COR_SELECAO, opacidade=0.45,
                   frente=True)
        self._ator("sel_pontos", cena.poli([p.xyz for p in m.pontos if p.id in por["ponto"]] or np.zeros((0, 3)),
                                           vertices=True), COR_SELECAO, frente=True, ponto=11)
        self.pedir_desenho()

    def realcar_armaduras(self, ids: set[int]) -> None:
        if self.modelo is not None:
            self._ator("sel_armaduras", cena.armaduras(self.modelo, ids), COR_SELECAO, 4.5, frente=True)
            self.pedir_desenho()

    def definir_plano(self, eixo: int, cota: float) -> None:
        mudou = eixo != self.eixo_plano
        self.eixo_plano, self.cota = eixo, float(cota)
        if mudou and self.modo == PLANO:
            self.vista_inicial()
        self._grade()
        self.pedir_desenho()

    def _grade(self) -> None:
        """Grade do plano de trabalho, do tamanho do modelo com folga; e os eixos globais na origem."""
        if self.modo != PLANO:
            m = 0.6 * self._tamanho_simbolo() * 2
            o = np.zeros(3)
            for k, cor in enumerate(((0.95, 0.35, 0.35), (0.40, 0.85, 0.40), (0.45, 0.65, 1.0))):
                self._ator(f"eixo{k}", cena.poli([o, np.eye(3)[k] * m], np.array([[0, 1]])), cor, 2.5, frente=True)
            return
        u, v = self._uv()
        p = self._xyz if len(self._xyz) else np.zeros((1, 3))
        folga = max(2.0, 0.3 * cena.tamanho(self.modelo)) if self.modelo else 3.0
        lo, hi = p.min(axis=0) - folga, p.max(axis=0) + folga
        if not len(self._xyz):
            lo, hi = np.full(3, -1.0), np.full(3, 7.0)
        passo = self.passo or 1.0
        while max(hi[u] - lo[u], hi[v] - lo[v]) / passo > 80:
            passo *= 2
        us = np.arange(math.floor(lo[u] / passo), math.ceil(hi[u] / passo) + 1) * passo
        vs = np.arange(math.floor(lo[v] / passo), math.ceil(hi[v] / passo) + 1) * passo
        pts = np.zeros((2 * (len(us) + len(vs)), 3))
        pts[:, self.eixo_plano] = self.cota
        n = 2 * len(us)
        pts[:n, u], pts[0:n:2, v], pts[1:n:2, v] = np.repeat(us, 2), vs[0], vs[-1]
        pts[n:, v], pts[n::2, u], pts[n + 1::2, u] = np.repeat(vs, 2), us[0], us[-1]
        self._ator("grade", cena.poli(pts, np.arange(len(pts)).reshape(-1, 2)), COR_GRADE, 1.0, 0.45)
        o = np.zeros(3)
        o[self.eixo_plano] = self.cota
        eixo = np.concatenate([[o, o + np.eye(3)[k] * passo] for k in (u, v)])
        self._ator("eixos", cena.poli(eixo, np.array([[0, 1], [2, 3]])), COR_TEXTO, 2.0)
        self._textos("eixos_t", cena.com_textos(eixo[[1, 3]], ["XYZ"[u], "XYZ"[v]]))

    def _uv(self) -> tuple[int, int]:
        return {0: (1, 2), 1: (0, 2), 2: (0, 1)}[self.eixo_plano]

    # ------------------------------------------------------------------ resultados
    CAMADAS_RESULTADO = ("campo", "malha", "barras_r", "indeformada", "diagrama", "diagrama_t", "reacoes", "reacoes_t",
                         "principais", "isolinhas", "leitura", "extremos", "extremos_t", "aco")

    def _limpar_resultado(self) -> None:
        self.ocultar(*self.CAMADAS_RESULTADO)
        self._tirar_legenda()
        self._campo = None

    def mostrar_resultado(self, r: an.Resultado, nome: str, op: dict, texto) -> None:
        """`op`: campo (grandeza ou None), face, titulo, para_tela (fator), faixa (mín., máx.) ou None, deformada (fator já
        em escala), malha, indeformada, diagrama (esforço ou None), escala_diagrama, reacoes, principais, isolinhas,
        vinculos. Na carga última (`csfm.EstadoArmado`), também aco: "linhas" ou "cores" (a tensão nas barras)."""
        self.modelo, self.resultado = r.modelo, r
        m = r.modelo
        s = self._tamanho_simbolo()
        xyz = cena.deslocar(r, nome, op["deformada"])
        self._xyz_r = xyz
        self._faces = cena.faces_dos_solidos(m)
        self.ocultar("cargas", "cargas_t", "rotulos", "pontos", "barras", "rotulas", "areas", "sel_areas", "sel_barras",
                     "solidos", "sel_solidos", "bordas_s",
                     "sel_pontos", "bordas", "aberturas", "grade", "leitura", "armaduras", "sel_armaduras")
        if op["vinculos"]:
            ap, molas = cena.vinculos(m, s)
            self._ator("vinculos", ap, COR_VINCULO, 1.6, luz=self.modo == LIVRE)
            self._ator("molas", molas, COR_VINCULO, 1.6)
        else:
            self.ocultar("vinculos", "molas")
        if op["indeformada"] and op["deformada"]:
            self._ator("bordas", cena.bordas(m), COR_BORDA, 1.0, 0.5)
            self._ator("bordas_s", cena.bordas_dos_solidos(self._faces), COR_BORDA, 1.0, 0.5)
            self._ator("indeformada", cena.barras_malha(r, r.malha.nos), COR_BORDA, 1.0, 0.5)
        else:
            self.ocultar("indeformada")
            if not op["deformada"]:
                self._ator("bordas_s", cena.bordas_dos_solidos(self._faces), COR_BORDA, 1.4, frente=True)
        self._ator("barras_r", cena.barras_malha(r, xyz), COR_BARRA, 3.0, frente=True)
        self._mostrar_campo(r, nome, op, xyz)
        if op.get("aco"):
            self._aco(r, nome, op)
        else:
            self.ocultar("aco")
        if op["malha"]:
            self._ator("malha", cena.arestas(r, xyz), (0.12, 0.13, 0.15), 1.0, 0.7, frente=True)
        else:
            self.ocultar("malha")
        self._ator("bordas" if not (op["indeformada"] and op["deformada"]) else "aberturas",
                   cena.bordas(m) if not op["deformada"] else cena.poli(np.zeros((0, 3))), COR_BORDA, 1.4, frente=True)
        if op["diagrama"]:
            g, t = cena.diagrama(r, nome, op["diagrama"], op["escala_diagrama"], texto)
            self._por_sinal(self._ator("diagrama", g, (1, 1, 1), 1.6, 0.8), "sinal")
            self._textos("diagrama_t", t)
        else:
            self.ocultar("diagrama", "diagrama_t")
        if op["reacoes"]:
            g, t = cena.reacoes(r, nome, 2.6 * s, texto)
            self._ator("reacoes", g, COR_CARGA, 1.6, frente=True)
            self._textos("reacoes_t", t, COR_CARGA)
        else:
            self.ocultar("reacoes", "reacoes_t")
        if op["principais"]:
            self._por_sinal(self._ator("principais", cena.principais(r, nome, op["face"], xyz), (1, 1, 1), 2.0, frente=True),
                            "sinal")
        else:
            self.ocultar("principais")
        self.pedir_desenho()

    @staticmethod
    def _por_sinal(ator, nome: str) -> None:
        lut = vtkLookupTable()
        lut.SetNumberOfTableValues(2)
        lut.SetTableRange(-1, 1)
        lut.SetTableValue(0, *VERMELHO, 1.0)
        lut.SetTableValue(1, *AZUL, 1.0)
        lut.Build()
        m = ator.GetMapper()
        m.SetLookupTable(lut)
        m.SetScalarRange(-1, 1)
        m.SetScalarModeToUseCellFieldData()
        m.SelectColorArray(nome)
        m.ScalarVisibilityOn()

    def _aco(self, r, nome: str, op: dict) -> None:
        """As armaduras do modelo 2D sobre o campo, na posição deformada; com "cores", pela tensão."""
        p, s = r.aco
        if op["deformada"]:
            p = p + op["deformada"] * cena.no_ponto(r.malha, r.deslocamentos(nome)[:, :3], p.reshape(-1, 3)).reshape(p.shape)
        pd = cena.poli(p.reshape(-1, 3), np.arange(2 * len(p)).reshape(-1, 2))
        a = self._ator("aco", pd, (0.10, 0.11, 0.13), 2.0 if op["aco"] == "linhas" else 4.0, frente=True)
        m = a.GetMapper()
        m.ScalarVisibilityOff()
        if op["aco"] == "cores" and len(s):
            lo, hi = op["faixa"] or (min(float(s.min()), 0.0), max(float(s.max()), 1.0))
            cor = numpy_to_vtk(np.ascontiguousarray(s, float), deep=True)
            pd.GetCellData().SetScalars(cor)
            m.SetLookupTable(self._lut(lo, hi))
            m.SetScalarRange(lo, hi)
            m.SetScalarModeToUseCellData()
            m.SetColorModeToMapScalars()
            m.ScalarVisibilityOn()
            self._legenda(lo, hi, op["titulo"], 0)

    def _mostrar_campo(self, r, nome, op, xyz) -> None:
        self._tirar_legenda()
        if not len(r.quads):
            return
        sup = self._atores.get("campo")
        pd = sup.GetMapper().GetInput() if sup is not None and self._campo and self._campo[0] is r else None
        if pd is None:
            pd = cena.superficie(r, xyz)
        else:
            cena.trocar_pontos(pd, xyz[r.no])
        if not op["campo"]:
            a = self._ator("campo", pd, COR_AREA, opacidade=0.55)
            a.GetMapper().ScalarVisibilityOff()
            self.ocultar("isolinhas", "extremos", "extremos_t")
            self._campo = (r, None, 0.0, 0.0)
            return
        v = r.campo(op["campo"], nome, op["face"]) * op["para_tela"]
        cena.por_valores(pd, v)
        lo, hi = op["faixa"] or (float(v.min()), float(v.max()))
        if hi - lo < 1e-9 * max(abs(hi), abs(lo), 1e-6):
            lo, hi = lo - 0.5 * max(abs(lo), 1e-3), hi + 0.5 * max(abs(hi), 1e-3)
        a = self._ator("campo", pd, (1, 1, 1), luz=self.modo == LIVRE)
        lut = self._lut(lo, hi)
        m = a.GetMapper()
        m.ScalarVisibilityOn()
        m.SetScalarModeToUsePointData()
        m.SetColorModeToMapScalars()
        m.InterpolateScalarsBeforeMappingOn()
        m.SetLookupTable(lut)
        m.SetScalarRange(lo, hi)
        self._campo = (r, v, lo, hi)
        if op["isolinhas"]:
            from vtkmodules.vtkFiltersCore import vtkContourFilter
            f = vtkContourFilter()
            f.SetInputData(pd)
            f.GenerateValues(FAIXAS - 1, lo + (hi - lo) / FAIXAS, hi - (hi - lo) / FAIXAS)
            f.Update()
            self._ator("isolinhas", f.GetOutput(), (0.25, 0.26, 0.28), 1.0, frente=True)
        else:
            self.ocultar("isolinhas")
        vistos = np.unique(r.quads)                           # num sólido, o valor de dentro só aparece com o corte
        ks = [int(vistos[v[vistos].argmax()]), int(vistos[v[vistos].argmin()])]
        casas = 0 if max(abs(lo), abs(hi)) >= 1000 else 1 if max(abs(lo), abs(hi)) >= 100 else 2 if \
            max(abs(lo), abs(hi)) >= 1 else 4
        if not op.get("extremos", True):
            self.ocultar("extremos", "extremos_t")
            if self.modo == LIVRE or r.modelo.tipo != mo.ESPACIAL:
                self._legenda(lo, hi, op["titulo"], casas)
            return
        self._ator("extremos", cena.poli(xyz[r.no[ks]], vertices=True), (1, 1, 1), frente=True, ponto=8)
        self._textos("extremos_t", cena.com_textos(xyz[r.no[ks]], [f"  {t} {formatar_numero(v[k], casas)}"
                                                                   for t, k in zip(("máx.", "mín."), ks)]), (1, 1, 1), 14)
        if self.modo == LIVRE or r.modelo.tipo != mo.ESPACIAL:            # com duas vistas, uma escala só
            self._legenda(lo, hi, op["titulo"], casas)

    def _tirar_legenda(self) -> None:
        for a in self._legenda_atores:
            self.ren.RemoveViewProp(a)
        self._legenda_atores = []

    def _legenda(self, lo: float, hi: float, titulo: str, casas: int) -> None:
        """Escala de cores à direita, com o valor de cada divisa e vírgula decimal."""
        from vtkmodules.vtkRenderingCore import vtkCoordinate, vtkPolyDataMapper2D, vtkTextActor
        x0, x1, y0, alt = 0.925, 0.945, 0.08, 0.55
        y = y0 + alt * np.arange(FAIXAS + 1) / FAIXAS
        p = np.array([(x, v, 0.0) for v in y for x in (x0, x1)])
        k = 2 * np.arange(FAIXAS)
        pd = cena.poli(p, faces=np.column_stack([k, k + 1, k + 3, k + 2]))
        cor = numpy_to_vtk(np.arange(FAIXAS, dtype=float), deep=True)
        pd.GetCellData().SetScalars(cor)
        m = vtkPolyDataMapper2D()
        m.SetInputData(pd)
        m.SetLookupTable(self._lut(-0.5, FAIXAS - 0.5))
        m.SetScalarRange(-0.5, FAIXAS - 0.5)
        c = vtkCoordinate()
        c.SetCoordinateSystemToNormalizedViewport()
        m.SetTransformCoordinate(c)
        a = vtkActor2D()
        a.SetMapper(m)
        self._legenda_atores = [a]
        for v, t, tam in ((*((yy, formatar_numero(lo + (hi - lo) * i / FAIXAS, casas), 12) for i, yy in enumerate(y)),
                           (y0 + alt + 0.045, titulo, 13))):
            t_ = vtkTextActor()
            t_.SetInput(t)
            tp = t_.GetTextProperty()
            _letra(tp, tam)
            tp.SetJustificationToRight()
            tp.SetVerticalJustificationToCentered()
            t_.GetPositionCoordinate().SetCoordinateSystemToNormalizedViewport()
            t_.SetPosition(x1 if tam == 13 else x0 - 0.008, v if tam != 13 else v + 0.01)
            self._legenda_atores.append(t_)
        for a in self._legenda_atores:
            self.ren.AddViewProp(a)

    def _lut(self, lo: float, hi: float) -> vtkLookupTable:
        lut = vtkLookupTable()
        lut.SetNumberOfTableValues(FAIXAS)
        lut.SetTableRange(lo, hi)
        for k in range(FAIXAS):
            lut.SetTableValue(k, *_arco_iris(k / (FAIXAS - 1)), 0.0 if k in self._ocultas else 1.0)
        lut.Build()
        return lut

    def ler(self, x: float, y: float) -> dict | None:
        """O nó de resultado mais próximo do ponto da área sob o cursor (pixel do VTK)."""
        r = self.resultado
        if r is None or not len(r.quads):
            return None
        o, d = self.raio(x, y)
        quads = cena.quads_a_vista(r.malha)
        p = self._xyz_r[quads]
        t = np.minimum(*(cena.raio_nos_triangulos(o, d, p[:, c]) for c in ([0, 1, 2], [0, 2, 3])))
        k = int(t.argmin())
        if not np.isfinite(t[k]):
            return None
        n = int(np.linalg.norm(p[k] - (o + t[k] * d), axis=1).argmin())
        return {"no": int(r.quads[k, n]), "elemento": k, "area": int(cena.dono_a_vista(r.malha)[k]),
                "xyz": tuple(r.malha.nos[quads[k, n]].tolist())}

    def marcar_leitura(self, lt: dict | None) -> None:
        if lt is None or self.resultado is None:
            self.ocultar("leitura")
        else:
            self._ator("leitura", cena.poli([self._xyz_r[self.resultado.no[lt["no"]]]], vertices=True), COR_SELECAO,
                       frente=True, ponto=12)
        self.pedir_desenho()

    # ------------------------------------------------------------------ câmera
    def vista_inicial(self) -> None:
        cam = self.ren.GetActiveCamera()
        foco = np.zeros(3)
        if self.modo == PLANO:
            d, cima = {0: ((1, 0, 0), (0, 0, 1)), 1: ((0, -1, 0), (0, 0, 1)), 2: ((0, 0, 1), (0, 1, 0))}[self.eixo_plano]
        else:
            d, cima = (0.9, -1.5, 0.9), (0, 0, 1)
        cam.SetFocalPoint(*foco)
        cam.SetPosition(*(foco + 10.0 * np.array(d, float)))
        cam.SetViewUp(*cima)
        self.enquadrar()

    def enquadrar(self) -> None:
        """Câmera na direção atual, com o modelo inteiro e folga para os símbolos."""
        p = self._xyz if len(self._xyz) else np.array([(-0.5, 0, -0.5), (6.5, 0, 6.5), (0, 6.5, 0)], float)
        lo, hi = p.min(axis=0), p.max(axis=0)
        cam = self.ren.GetActiveCamera()
        if self.modo == PLANO:
            u, v = self._uv()
            c = (lo + hi) / 2
            d = np.array(cam.GetPosition()) - np.array(cam.GetFocalPoint())
            c[self.eixo_plano] = self.cota
            cam.SetFocalPoint(*c)
            cam.SetPosition(*(c + d / np.linalg.norm(d) * 100.0))
            w, h = self.janela.GetSize()
            folga = 0.13 * max(float(hi[u] - lo[u]), float(hi[v] - lo[v]), 1.0)
            escala = max((hi[v] - lo[v]) / 2 + folga, ((hi[u] - lo[u]) / 2 / 0.88 + folga) * h / max(w, 1))
            cam.SetParallelScale(escala)
            c[u] += 0.06 * escala * w / max(h, 1)              # a escala de cores ocupa a direita
            cam.SetPosition(*(c + d / np.linalg.norm(d) * 100.0))
            cam.SetFocalPoint(*c)
            self.pedir_desenho()
            return
        folga = 0.16 * max(float((hi - lo).max()), 1.0)
        self.ren.ResetCamera([v for k in range(3) for v in (lo[k] - folga, hi[k] + folga)])
        cam.Zoom(1.25)
        self.pedir_desenho()

    def _matriz(self) -> np.ndarray:
        w, h = self.janela.GetSize()
        m = self.ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(max(w, 1) / max(h, 1), -1, 1)
        return np.array([[m.GetElement(i, j) for j in range(4)] for i in range(4)])

    def na_janela(self, p: np.ndarray) -> np.ndarray:
        """Pontos do modelo em pixels do VTK (n, 2)."""
        p = np.asarray(p, float).reshape(-1, 3)
        q = np.column_stack([p, np.ones(len(p))]) @ self._matriz().T
        w, h = self.janela.GetSize()
        return (q[:, :2] / q[:, 3:4] + 1.0) / 2.0 * (w, h)

    def raio(self, x: float, y: float) -> tuple[np.ndarray, np.ndarray]:
        w, h = self.janela.GetSize()
        inv = np.linalg.inv(self._matriz())
        a, b = (inv @ np.array([2 * x / w - 1, 2 * y / h - 1, z, 1.0]) for z in (-1.0, 1.0))
        a, b = a[:3] / a[3], b[:3] / b[3]
        return a, (b - a) / np.linalg.norm(b - a)

    def no_plano(self, x: float, y: float) -> np.ndarray | None:
        o, d = self.raio(x, y)
        k = self.eixo_plano
        if abs(d[k]) < 1e-9:
            return None
        p = o + d * (self.cota - o[k]) / d[k]
        p[k] = self.cota
        return p

    def capturar(self, x: float, y: float) -> tuple[np.ndarray, str] | None:
        """O ponto do modelo para o pixel: ponto existente, meio ou pé na barra, senão a grade do plano."""
        if len(self._xyz):
            px = self.na_janela(self._xyz)
            d = np.hypot(*(px - (x, y)).T)
            d[~self._no_plano(self._xyz)] = np.inf
            k = int(d.argmin())
            if d[k] <= CAPTURA_PX:
                return self._xyz[k].copy(), "ponto"
            if self.modelo.barras or self.modelo.areas or self._faces:
                seg = self._segmentos()
                a, b = self.na_janela(seg[:, 0]), self.na_janela(seg[:, 1])
                dm = np.hypot(*((a + b) / 2 - (x, y)).T)
                dm[~self._no_plano(seg.mean(axis=1))] = np.inf
                k = int(dm.argmin())
                if dm[k] <= CAPTURA_PX:
                    return seg[k].mean(axis=0), "meio"
        p = self.no_plano(x, y)
        if p is None:
            return None
        if self.passo > 0:
            u, v = self._uv()
            p[[u, v]] = np.round(p[[u, v]] / self.passo) * self.passo
            return p, "grade"
        return p, ""

    def _segmentos(self) -> np.ndarray:
        """Barras e lados das áreas e das faces dos sólidos (n, 2, 3)."""
        m = self.modelo
        x = {p.id: p.xyz for p in m.pontos}
        s = [(x[b.i], x[b.j]) for b in m.barras]
        for a in m.areas:
            s += [(x[p], x[q]) for p, q in zip(a.pontos, a.pontos[1:] + a.pontos[:1])]
        lados = [np.stack([c, np.roll(c, -1, axis=0)], axis=1) for *_x, c, _v in self._faces]
        return np.concatenate([np.array(s, float).reshape(-1, 2, 3), *lados])

    # ------------------------------------------------------------------ gestos (pixels do VTK, origem embaixo)
    def _ligar(self) -> None:
        eu = weakref.ref(self)                                # o VTK não prende a vista (`observadores_vtk`)

        def ouvir(evento, f):
            def tratar(iren, _evento):
                if (v := eu()) is not None:
                    f(v, *iren.GetEventPosition())
            self.interator.AddObserver(evento, tratar, 5.0)
        ouvir("LeftButtonPressEvent", lambda v, x, y: v.apertar("e", x, y, bool(v.interator.GetShiftKey()), v.interator.GetRepeatCount() > 0))
        ouvir("LeftButtonReleaseEvent", lambda v, x, y: v.soltar(x, y, bool(v.interator.GetControlKey() or v.interator.GetShiftKey())))
        for b in ("Middle", "Right"):
            ouvir(f"{b}ButtonPressEvent", lambda v, x, y, b=b: v.apertar(b[0].lower(), x, y))
            ouvir(f"{b}ButtonReleaseEvent", lambda v, x, y: v.soltar(x, y))
        ouvir("MouseMoveEvent", lambda v, x, y: v.mover(x, y, bool(v.interator.GetShiftKey())))
        ouvir("MouseWheelForwardEvent", lambda v, x, y: v.rodar(1, x, y))
        ouvir("MouseWheelBackwardEvent", lambda v, x, y: v.rodar(-1, x, y))
        soltar_na_destruicao(self.interator)

    def definir_ferramenta(self, nome: str) -> None:
        self.ferramenta = nome
        self.pontos = []
        self._previa(None)
        alvo = self.interator or self
        alvo.setCursor(Qt.CursorShape.ArrowCursor if nome == "selecionar" else Qt.CursorShape.CrossCursor)

    def apertar(self, botao: str, x: float, y: float, janela: bool = False, duplo: bool = False) -> None:
        self._gesto = [botao, x, y, x, y, False, janela, duplo]

    def mover(self, x: float, y: float, reto: bool = False) -> None:
        g = self._gesto
        if g is None:
            self._passar(x, y, reto)
            return
        botao, x0, y0, xa, ya, arrastou, janela, _d = g
        if not arrastou and max(abs(x - x0), abs(y - y0)) <= ARRASTO_PX:
            return
        g[5] = True
        g[3], g[4] = x, y
        if botao in ("m", "r"):
            self._deslocar(x - xa, y - ya)
        elif self.modo == LIVRE and not janela:
            self._girar(x - xa, y - ya)
        elif self.ferramenta == "selecionar":
            self._caixa(x0, y0, x, y)

    def soltar(self, x: float, y: float, somar: bool = False) -> None:
        g, self._gesto = self._gesto, None
        if g is None:
            return
        botao, x0, y0, _xa, _ya, arrastou, janela, duplo = g
        if botao == "r" and not arrastou:
            self.terminar()
        elif botao == "e":
            if not arrastou:
                self._clicar(x, y, somar, duplo)
            elif self.ferramenta == "selecionar" and (self.modo == PLANO or janela):
                self._atores["caixa"].VisibilityOff()
                if self.resultado is None:
                    self.selecaoPedida.emit(self.na_caixa(x0, y0, x, y), somar)
                self.pedir_desenho()

    def _clicar(self, x: float, y: float, somar: bool, duplo: bool) -> None:
        if self.resultado is not None:
            self.leituraPedida.emit(self.ler(x, y))
            return
        n = FERRAMENTAS[self.ferramenta]
        if n is None:
            alvo = self.alvo(x, y)
            self.selecaoPedida.emit({alvo} if alvo else set(), somar)
            return
        if duplo and n == 0:
            self.terminar()
            return
        p = self._com_ortogonal(self.capturar(x, y), self._reto)
        if p is not None:
            self.digitar(p[0])

    _reto = False

    def digitar(self, p) -> None:
        """Mais um ponto da ferramenta em curso (clique ou coordenada digitada)."""
        p = np.asarray(p, float)
        n = FERRAMENTAS[self.ferramenta]
        if n is None or (self.pontos and np.linalg.norm(self.pontos[-1] - p) < 1e-6):
            return
        if n == 0 and len(self.pontos) > 2 and np.linalg.norm(self.pontos[0] - p) < 1e-6:
            self.terminar()
            return
        self.pontos.append(p)
        if n and len(self.pontos) == n:
            pts, self.pontos = self.pontos, []
            if self.ferramenta == "barra":
                self.pontos = [pts[-1]]                         # a próxima barra segue da ponta desta
            self.pontosDefinidos.emit(self.ferramenta, self._retangulo(*pts) if self.ferramenta.endswith("_ret") else pts)
        self._previa(self._cursor)

    def _retangulo(self, a, b) -> list[np.ndarray]:
        u, v = self._uv()
        c = [a.copy() for _ in range(4)]
        c[1][u] = c[2][u] = b[u]
        c[2][v] = c[3][v] = b[v]
        return c

    def terminar(self) -> None:
        """Fecha a área em curso, ou larga a ferramenta."""
        pts, self.pontos = self.pontos, []
        if FERRAMENTAS[self.ferramenta] == 0 and len(pts) >= 3:
            self.pontosDefinidos.emit(self.ferramenta, pts)
        elif not pts and self.ferramenta != "selecionar":
            self.pontosDefinidos.emit("", [])
        self._previa(None)

    def _com_ortogonal(self, c, reto: bool):
        if c is None or not reto or not self.pontos or c[1] == "ponto":
            return c
        p = c[0]
        d = p - self.pontos[-1]
        k = int(np.abs(d).argmax())
        q = self.pontos[-1].copy()
        q[k] = p[k]
        return q, "ortogonal"

    def _passar(self, x: float, y: float, reto: bool) -> None:
        self._reto = reto
        if self.resultado is not None:
            return
        if self.ferramenta == "selecionar":
            return
        c = self._com_ortogonal(self.capturar(x, y), reto)
        if c is None:
            return
        p, tipo = c
        self._cursor = p
        self._ator("captura", cena.poli([p], vertices=True), COR_SELECAO if tipo in ("ponto", "meio") else COR_TEXTO,
                   frente=True, ponto=10)
        self._previa(p)
        texto = "X = {}   Y = {}   Z = {} m".format(*(f"{v:.3f}".replace(".", ",") for v in p))
        if self.pontos:
            texto += "   L = " + f"{np.linalg.norm(p - self.pontos[-1]):.3f} m".replace(".", ",")
        self.cursorMudou.emit(texto + (f"   ({tipo})" if tipo else ""))

    def _previa(self, p) -> None:
        if self.ferramenta == "selecionar":
            self.ocultar("captura")
        if not self.pontos or p is None:
            self.ocultar("previa")
        elif self.ferramenta.endswith("_ret"):
            r = self._retangulo(self.pontos[0], np.asarray(p))
            self._ator("previa", cena.poli([*r, r[0]], [[0, 1, 2, 3, 4]]), COR_SELECAO, 2.0, frente=True)
        else:
            q = [*self.pontos, np.asarray(p)]
            if FERRAMENTAS[self.ferramenta] == 0 and len(q) > 2:
                q.append(self.pontos[0])
            self._ator("previa", cena.poli(q, [list(range(len(q)))]), COR_SELECAO, 2.0, frente=True)
        self.pedir_desenho()

    # ------------------------------------------------------------------ escolha
    def alvo(self, x: float, y: float) -> tuple[str, int] | None:
        m = self.modelo
        if m is None or not len(self._xyz):
            return None
        px = self.na_janela(self._xyz)
        d = np.hypot(*(px - (x, y)).T)
        aqui = self._no_plano(self._xyz)
        d[~aqui] = np.inf
        k = int(d.argmin())
        if d[k] <= ESCOLHA_PX:
            return "ponto", m.pontos[k].id
        pos = {p.id: i for i, p in enumerate(m.pontos)}
        if m.barras:
            a, b = px[[pos[q.i] for q in m.barras]], px[[pos[q.j] for q in m.barras]]
            v = b - a
            t = np.clip(np.einsum("ij,ij->i", (x, y) - a, v) / np.maximum(np.einsum("ij,ij->i", v, v), 1e-9), 0, 1)
            d = np.hypot(*(a + t[:, None] * v - (x, y)).T)
            d[~np.array([aqui[pos[q.i]] and aqui[pos[q.j]] for q in m.barras])] = np.inf
            k = int(d.argmin())
            if d[k] <= ESCOLHA_PX:
                return "barra", m.barras[k].id
        from estructo.mef.malha import _dentro, eixos_da_area
        o, dr = self.raio(x, y)
        achado = None
        for a in m.areas:
            ks = [pos[p] for p in a.pontos]
            if not aqui[ks].all():
                continue
            c = self._xyz[ks]
            try:
                r = eixos_da_area(c)
            except mo.ModeloInvalido:
                continue
            den = r[2] @ dr
            if abs(den) < 1e-9:
                continue
            t = float((c[0] - o) @ r[2] / den)
            uv = (o + t * dr - c[0]) @ r[:2].T
            if _dentro(uv[None], (c - c[0]) @ r[:2].T)[0] and (achado is None or (t - (1e-6 if a.abertura else 0)) < achado[0]):
                achado = (t - (1e-6 if a.abertura else 0), a.id)
        t = cena.raio_nos_triangulos(o, dr, self._tri[0])
        if len(t):
            fora = ~self._no_plano(o + np.where(np.isfinite(t), t, 0.0)[:, None] * dr)
            t[fora] = np.inf
            k = int(t.argmin())
            if np.isfinite(t[k]) and (achado is None or t[k] < achado[0]):
                f = self._faces[self._tri[1][k]]
                return ("face", f[:2]) if self.por_face else ("solido", f[0])
        return ("area", achado[1]) if achado else None

    def na_caixa(self, x0, y0, x1, y1) -> set[tuple[str, int]]:
        """Da esquerda para a direita, o que está inteiro na janela; da direita para a esquerda, o que ela toca."""
        m = self.modelo
        if m is None or not len(self._xyz):
            return set()
        toca = x1 < x0
        lo, hi = np.minimum((x0, y0), (x1, y1)), np.maximum((x0, y0), (x1, y1))
        px = self.na_janela(self._xyz)
        aqui = self._no_plano(self._xyz)
        dentro = ((px >= lo) & (px <= hi)).all(axis=1) & aqui
        pos = {p.id: i for i, p in enumerate(m.pontos)}
        saida = {("ponto", p.id) for p, d in zip(m.pontos, dentro) if d}

        def cruza(a, b) -> bool:
            q = a + np.linspace(0, 1, 41)[:, None] * (b - a)
            return bool(((q >= lo) & (q <= hi)).all(axis=1).any())
        for tipo, lista in (("barra", [(b.id, [b.i, b.j]) for b in m.barras]), ("area", [(a.id, a.pontos) for a in m.areas])):
            for k, ps in lista:
                q = [pos[p] for p in ps]
                if aqui[q].all() and (dentro[q].all() or toca and (dentro[q].any() or any(cruza(px[a], px[b]) for a, b in zip(q, q[1:] + q[:1])))):
                    saida.add((tipo, k))
        por: dict = {}                                        # sólido ou face → vértices na janela, só os do plano de trabalho
        for s, f, c, _v in self._faces:
            q, no = self.na_janela(c), self._no_plano(c)
            if no.all():
                por.setdefault(("face", (s, f)) if self.por_face else ("solido", s), []).append(((q >= lo) & (q <= hi)).all(axis=1))
        return saida | {k for k, v in por.items() if (np.concatenate(v).any() if toca else np.concatenate(v).all())}

    def _caixa(self, x0, y0, x1, y1) -> None:
        w, h = self.janela.GetSize()
        o = [self.raio(x, y)[0] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))]
        d = self.raio((x0 + x1) / 2, (y0 + y1) / 2)[1]
        perto, longe = self.ren.GetActiveCamera().GetClippingRange()
        self._ator("caixa", cena.poli(np.array(o) + d * (longe - perto) * 1e-3, [[0, 1, 2, 3, 4]]),
                   COR_VINCULO if x1 < x0 else COR_SELECAO, 1.5)
        self.pedir_desenho()

    # ------------------------------------------------------------------ navegação
    def _deslocar(self, dx: float, dy: float) -> None:
        cam = self.ren.GetActiveCamera()
        f, p, cima = (np.array(v) for v in (cam.GetFocalPoint(), cam.GetPosition(), cam.GetViewUp()))
        frente = (f - p) / np.linalg.norm(f - p)
        lado = np.cross(frente, cima)
        lado /= np.linalg.norm(lado)
        alto = np.cross(lado, frente)
        h = self.janela.GetSize()[1]
        por_px = 2 * (cam.GetParallelScale() if cam.GetParallelProjection()
                      else np.linalg.norm(f - p) * math.tan(math.radians(cam.GetViewAngle() / 2))) / h
        v = -(lado * dx + alto * dy) * por_px
        cam.SetFocalPoint(*(f + v))
        cam.SetPosition(*(p + v))
        self.pedir_desenho()

    def _girar(self, dx: float, dy: float) -> None:
        """Órbita com o Z sempre em pé."""
        cam = self.ren.GetActiveCamera()
        f, p = np.array(cam.GetFocalPoint()), np.array(cam.GetPosition())
        v = p - f
        r = np.linalg.norm(v)
        az, el = math.atan2(v[1], v[0]), math.asin(max(-1.0, min(1.0, v[2] / r)))
        if abs(v[2]) > 0.9999 * r:                              # vista de topo: o azimute vem do «para cima» da câmera
            c = cam.GetViewUp()
            az = math.atan2(-c[1], -c[0]) if v[2] > 0 else math.atan2(c[1], c[0])
        az -= dx * 0.008
        el = max(-1.55, min(1.55, el - dy * 0.008))
        cam.SetPosition(*(f + r * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])))
        cam.SetViewUp(0, 0, 1)
        self.pedir_desenho()

    def rodar(self, sentido: int, x: float, y: float) -> None:
        cam = self.ren.GetActiveCamera()
        k = 1.18 ** sentido
        if cam.GetParallelProjection():
            o = self.raio(x, y)[0]
            cam.SetParallelScale(cam.GetParallelScale() / k)
            v = o - self.raio(x, y)[0]
        else:
            f, p = np.array(cam.GetFocalPoint()), np.array(cam.GetPosition())
            _o, d = self.raio(x, y)
            v = d * np.linalg.norm(f - p) * (1 - 1 / k)
            n = (f - p) / np.linalg.norm(f - p)
            v = v - n * (v @ n)                                 # o foco anda no plano da tela; a distância encurta
            cam.SetPosition(*(f - (f - p) / k))
        cam.SetFocalPoint(*(np.array(cam.GetFocalPoint()) + v))
        cam.SetPosition(*(np.array(cam.GetPosition()) + v))
        self.pedir_desenho()

    # ------------------------------------------------------------------ saída
    def imagem(self):
        """QImage do que está na vista (memorial e capturas)."""
        from PySide6.QtGui import QImage
        from vtkmodules.util.numpy_support import vtk_to_numpy
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        self.desenhar()
        f = vtkWindowToImageFilter()
        f.SetInput(self.janela)
        f.ReadFrontBufferOff()
        f.SetInputBufferTypeToRGB()
        f.Update()
        o = f.GetOutput()
        w, h, _ = o.GetDimensions()
        a = np.ascontiguousarray(vtk_to_numpy(o.GetPointData().GetScalars()).reshape(h, w, 3)[::-1])
        return QImage(a.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()

    def encerrar(self) -> None:
        """Libera o contexto OpenGL, uma vez só; um desenho ainda na fila não pode refazê-lo (`vista3d.widget`, J.7)."""
        self._timer.stop()
        self._descanso.stop()
        if self.fechada:
            return
        self.fechada = True
        if self.interator is not None:
            self.interator.setUpdatesEnabled(False)
            self.interator.hide()
            self.interator.Finalize()
        else:
            self.janela.Finalize()

    def closeEvent(self, evento) -> None:                       # noqa: N802 (nome do Qt)
        self.encerrar()
        super().closeEvent(evento)
