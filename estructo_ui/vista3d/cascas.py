"""K.9d2: vista 3D dos resultados em cascas (escadas especiais), com as cores e a legenda do visualizador de esforços.

A cena vem de `estructo.escadas_especiais.vista` (sem Qt); aqui só se pinta: a laje com a espessura, em faixas ou em
cores contínuas, a malha, os eixos locais, a deformada sobre o contorno da indeformada, os apoios, a viga, o valor sob o
cursor e os marcadores com rótulo (o máximo, o mínimo e os que o clique fixa).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from estructo.analitico import visualizador_esforcos as ve
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import vista as vi
from estructo_ui.janelas.visualizador_esforcos import (
    COR_FUNDO_TQS,
    COR_INDEFORMADA,
    ajustar_legendas,
    barra_de_legenda,
)
from estructo_ui.vista3d.widget import Vista3D

COR_SEM_RESULTADO = (0.62, 0.65, 0.68)
COR_MALHA = (0.10, 0.11, 0.12)
COR_ENGASTE = (0.45, 0.48, 0.52)
COR_APOIO = (0.93, 0.62, 0.30)
CORES_EIXOS = ((0.95, 0.30, 0.25), (0.25, 0.80, 0.35), (0.30, 0.55, 1.0))      # 1, 2 e a normal
N_CONTINUO = 256
OLHAR = (-1, -1, 1)              # a vista de abertura: quem sobe o primeiro lance, pela direita dele
FOLGA_DO_QUADRO = 0.80           # a escada ocupa 80 % da vista (a legenda fica à esquerda e o cubo à direita)


@dataclass
class OpcoesCascas:
    grandeza: str = "m11"
    escala_cor: str = "arco_iris"
    faixas: bool = True
    suavizar: bool = True
    malha: bool = True
    eixos: bool = False
    deformada: bool = False
    ampliacao: float = 1.0
    extremos: bool = True
    marcados: list[int] = field(default_factory=list)      # elementos que o clique marcou


def _vetor(a, tipo=None):
    from vtkmodules.util.numpy_support import numpy_to_vtk
    return numpy_to_vtk(np.ascontiguousarray(a), deep=True) if tipo is None else \
        numpy_to_vtk(np.ascontiguousarray(a), deep=True, array_type=tipo)


def _malha_vtk(pontos: np.ndarray, celulas: np.ndarray, linhas: bool = False):
    from vtkmodules.util.numpy_support import numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    pts = vtkPoints()
    pts.SetData(_vetor(np.asarray(pontos, float)))
    cel = vtkCellArray()
    n, k = celulas.shape
    cel.SetCells(n, numpy_to_vtkIdTypeArray(np.column_stack([np.full(n, k), celulas]).astype(np.int64).ravel(), deep=True))
    poly = vtkPolyData()
    poly.SetPoints(pts)
    (poly.SetLines if linhas else poly.SetPolys)(cel)
    return poly


def _ator(poly, cor=None, largura: float = 1.0, luz: bool = False):
    from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
    mapa = vtkPolyDataMapper()
    mapa.SetInputData(poly)
    mapa.ScalarVisibilityOff()
    a = vtkActor()
    a.SetMapper(mapa)
    p = a.GetProperty()
    if cor is not None:
        p.SetColor(*cor)
    p.SetLineWidth(largura)
    if luz:
        p.SetAmbient(0.55)
        p.SetDiffuse(0.45)
    else:
        p.LightingOff()
    return a


def tabela_de_cores(escala: str, lo: float, hi: float, faixas: bool):
    """A tabela do VTK: as 14 faixas da legenda ou a mesma escala corrida."""
    from vtkmodules.vtkCommonCore import vtkLookupTable
    n = ve.N_FAIXAS if faixas else N_CONTINUO
    if hi <= lo:
        lo, hi = lo - 1e-9, lo + 1e-9
    if faixas:
        cores = [ve.acender(c) for c in reversed(ve.legenda_escala(escala, lo, hi).cores)]
    else:
        v = lo + (hi - lo) * (np.arange(n) + 0.5) / n
        cores = ve.cores_escala(escala, v, lo, hi, ve.legenda_escala(escala, lo, hi))
    lut = vtkLookupTable()
    lut.SetNumberOfTableValues(n)
    for i, c in enumerate(cores):
        lut.SetTableValue(i, *(float(x) for x in c), 1.0)
    lut.SetTableRange(lo, hi)
    lut.Build()
    return lut


def _pintar(ator, poly, valores, lut) -> None:
    poly.GetPointData().SetScalars(_vetor(np.asarray(valores, float)))
    m = ator.GetMapper()
    m.ScalarVisibilityOn()
    m.SetLookupTable(lut)
    m.UseLookupTableScalarRangeOn()
    m.InterpolateScalarsBeforeMappingOn()                   # as divisas das faixas saem retas dentro do elemento


def _bloco(centro, u, v, w, a: float, b: float, c: float):
    """Paralelepípedo de lados a, b, c nas direções u, v, w: (pontos, faces)."""
    s = np.array([(i, j, k) for i in (-.5, .5) for j in (-.5, .5) for k in (-.5, .5)])
    p = np.asarray(centro) + s @ np.array([np.asarray(u) * a, np.asarray(v) * b, np.asarray(w) * c])
    return p, np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])


def _apoio(m: an.Malha, e: an.EscadaEspecial, nos: list[int], fora: np.ndarray, engaste: bool):
    """Bloco do engaste (a escada entra nele) ou régua embaixo da borda apoiada; `fora`: para onde sai, em planta."""
    x = np.array([m.nos[n] for n in nos], float)
    centro = x.mean(axis=0)
    z = np.array([0.0, 0.0, 1.0])
    fora = fora - (fora @ z) * z
    fora = fora / np.linalg.norm(fora)
    lado = np.cross(z, fora)
    largura = max(float(np.ptp(x @ lado)), e.viga_b or 0.0) + 0.16
    t = e.viga_h if m.viga else e.espessura
    if engaste:
        return _bloco(centro + fora * 0.15, fora, lado, z, 0.30, largura, max(1.5 * t, 0.30))
    return _bloco(centro - z * (0.62 * t + 0.05), fora, lado, z, 0.10, largura, 0.10)


class VistaCascas(Vista3D):
    """A Vista3D com a escada em cascas no lugar do edifício. O cubo, a órbita, o pan e o zoom são os de sempre."""

    def __init__(self, parent=None, fundo_escuro: bool = True) -> None:
        super().__init__(parent, fundo_escuro)
        self.barra_flutuante.hide()                         # cortes, medição e visibilidade são das peças do edifício
        self.renderer.ren.AddObserver("StartEvent", lambda ren, _e: ajustar_legendas(ren))
        self.opcoes = OpcoesCascas()
        self.escada: an.EscadaEspecial | None = None
        self.malha: an.Malha | None = None
        self.resultado: an.ResultadoCaso | None = None
        self.unidade, self.divisor, self.casas = "", 1.0, 2
        self.valor_no_cursor = True
        self._atores: dict[str, list] = {}
        self._dica = None
        self._realce = None
        self._sup: vi.Superficie | None = None
        self.cena.caixa = lambda _prismas=None: self.caixa_da_escada()     # Enquadrar, vistas padrão e cubo
        self._enquadrar_da_cena, self.cena.enquadrar = self.cena.enquadrar, self._enquadrar_justo
        self.renderer.fundos_do_tema = (self.renderer.fundos_do_tema[0], COR_FUNDO_TQS)
        self.renderer.definir_fundo_escuro(fundo_escuro)
        self.ligar_preselecao(True)

    # --- dados ------------------------------------------------------------------------------------------------------
    def mostrar(self, escada, malha, resultado=None, enquadrar: bool = False) -> None:
        """A escada com o resultado (uma combinação) ou, sem ele, só a geometria em cinza."""
        if malha is not self.malha:
            self.opcoes.marcados = []
        self.escada, self.malha, self.resultado = escada, malha, resultado
        self.redesenhar()
        if enquadrar:
            self.orientar(OLHAR)

    def _enquadrar_justo(self, *args, **kw):
        """O Enquadrar da cena seguido do ajuste pela projeção dos nós: a escada, comprida, ficava pequena no quadro."""
        cam = self._enquadrar_da_cena(*args, **kw)
        ren = self.renderer.ren
        largura, altura = ren.GetSize()
        if self.malha is None or largura < 2 or altura < 2:
            return cam
        c = ren.GetActiveCamera()
        x = np.column_stack([np.array(self.malha.nos, float), np.ones(len(self.malha.nos))])
        for _ in range(4):
            mt = c.GetCompositeProjectionTransformMatrix(largura / altura, -1.0, 1.0)
            h = x @ np.array([[mt.GetElement(i, j) for j in range(4)] for i in range(4)]).T
            q = h[:, :2] / h[:, 3:]
            meio, tam = (q.min(axis=0) + q.max(axis=0)) / 2, (q.max(axis=0) - q.min(axis=0)).max() / 2
            frente = np.array(c.GetDirectionOfProjection())
            cima = np.array(c.GetViewUp()) - (np.array(c.GetViewUp()) @ frente) * frente
            cima /= np.linalg.norm(cima)
            meia = c.GetParallelScale() if c.GetParallelProjection() else \
                c.GetDistance() * np.tan(np.radians(c.GetViewAngle()) / 2)
            d = (meio[0] * largura / altura * np.cross(frente, cima) + meio[1] * cima) * meia
            c.SetFocalPoint(*(np.array(c.GetFocalPoint()) + d))
            c.SetPosition(*(np.array(c.GetPosition()) + d))
            f = FOLGA_DO_QUADRO / max(tam, 1e-6)
            if c.GetParallelProjection():
                c.SetParallelScale(c.GetParallelScale() / f)
            else:
                c.Dolly(f)
        ren.ResetCameraClippingRange()
        self.cena.camera = self.renderer.camera()
        return self.cena.camera

    def definir_unidade(self, unidade: str, divisor: float, casas: int) -> None:
        """Unidade dos valores mostrados: valor na tela = valor interno / divisor."""
        self.unidade, self.divisor, self.casas = unidade, divisor, casas

    def caixa_da_escada(self):
        if self.malha is None:
            return None
        x = np.array(self.malha.nos, float)
        return (*x.min(axis=0), *x.max(axis=0))

    def texto_do_valor(self, v: float) -> str:
        from estructo import unidades as un
        v = round(v / self.divisor, self.casas)
        return f"{un.formatar_numero(v + 0.0, self.casas)} {self.unidade}"

    # --- desenho ----------------------------------------------------------------------------------------------------
    def redesenhar(self) -> None:
        ren = self.renderer.ren
        for lista in self._atores.values():
            for a in lista:
                ren.RemoveActor(a)
        self._atores = {}
        self._apagar_dica()
        if self.malha is not None:
            self._atores = self._montar()
            for lista in self._atores.values():
                for a in lista:
                    ren.AddActor(a)
            ren.ResetCameraClippingRange()
        self.desenhar()

    def _montar(self) -> dict[str, list]:
        m, e, r, o = self.malha, self.escada, self.resultado, self.opcoes
        saida: dict[str, list] = {}
        desl, fator = (r.deslocamentos, o.ampliacao) if r is not None and o.deformada else (None, 0.0)
        sup = self._sup = vi.superficie(m, e.espessura, desl, fator)
        poly = _malha_vtk(sup.pontos, sup.faces)
        laje = _ator(poly, COR_SEM_RESULTADO, luz=True)
        lut = None
        if r is not None:
            lo, hi = (v / self.divisor for v in vi.limites(m, r, o.grandeza))
            lut = tabela_de_cores(o.escala_cor, lo, hi, o.faixas)
            v = vi.valores_cantos(m, r, o.grandeza, o.suavizar).ravel()[sup.canto] / self.divisor
            _pintar(laje, poly, v, lut)
        saida["laje"] = [laje]
        # a malha e a borda ficam na superfície: puxadas para a câmera, para não sumirem nela
        borda = _ator(_malha_vtk(sup.pontos, sup.borda, True), COR_MALHA, 1.6)
        linhas = [borda]
        if o.malha:
            linhas.append(_ator(_malha_vtk(sup.pontos, sup.contorno, True), COR_MALHA, 1.0))
        for a in linhas:
            mp = a.GetMapper()
            mp.SetResolveCoincidentTopologyToPolygonOffset()
            mp.SetRelativeCoincidentTopologyLineOffsetParameters(-2.0, -2.0)
        saida["malha"] = linhas
        if desl is not None:
            s0 = vi.superficie(m, e.espessura)
            a = _ator(_malha_vtk(s0.pontos, s0.borda, True), COR_INDEFORMADA, 1.0)
            a.GetProperty().SetOpacity(0.75)
            saida["indeformada"] = [a]
        if m.viga:
            saida["viga"] = [self._viga(desl, fator, lut)]
        saida["apoios"] = self._apoios()
        if o.eixos:
            saida["eixos"] = self._eixos(desl, fator)
        if r is not None:
            g = vi.GRANDEZAS[o.grandeza]
            barra = barra_de_legenda(lut, self.unidade, titulo=g.nome)
            barra.SetMaximumNumberOfColors(ve.N_FAIXAS if o.faixas else N_CONTINUO)
            barra.SetLabelFormat(f"%-#6.{self.casas}f")
            saida["legenda"] = [barra]
            saida["marcas"] = self._marcas()
        return saida

    def _viga(self, desl, fator: float, lut):
        m, e = self.malha, self.escada
        x = np.array([m.nos[n] for n in m.viga], float)
        t = x[-1] - x[0]
        t /= np.linalg.norm(t)
        esq = np.array([0.0, 1.0, 0.0])                     # as escadas com viga sobem em x
        nor = np.cross(t, esq)
        if desl is not None:
            x = x + fator * desl[m.viga][:, :3]
        s = [(-1, 1), (1, 1), (1, -1), (-1, -1)]
        p = np.concatenate([x[:, None] + np.array([a * esq * e.viga_b / 2 + b * nor * e.viga_h / 2 for a, b in s])])
        n = len(x)
        faces = [[4 * i + a, 4 * i + (a + 1) % 4, 4 * i + 4 + (a + 1) % 4, 4 * i + 4 + a]
                 for i in range(n - 1) for a in range(4)] + [[0, 1, 2, 3], [4 * n - 4 + a for a in (3, 2, 1, 0)]]
        poly = _malha_vtk(p.reshape(-1, 3), np.array(faces))
        a = _ator(poly, COR_SEM_RESULTADO, luz=True)
        if lut is not None and vi.GRANDEZAS[self.opcoes.grandeza].tipo == "deslocamento":
            v = vi.valores_nos(self.resultado, self.opcoes.grandeza)[m.viga] / self.divisor
            _pintar(a, poly, np.repeat(v, 4), lut)
        return a

    def _apoios(self) -> list:
        m, e = self.malha, self.escada
        x = np.array(m.nos, float)
        saida = []

        def junta(nos, fora, tipo):
            engaste = tipo == "Engastado"
            saida.append(_ator(_malha_vtk(*_apoio(m, e, nos, fora, engaste)), COR_ENGASTE if engaste else COR_APOIO, luz=True))
        if m.viga:
            t = x[m.viga[-1]] - x[m.viga[0]]
            junta(m.pe, -t, e.apoio_pe)
            junta(m.topo, t, e.apoio_topo)
            return saida
        _c, eixos = vi.eixos_locais(m)
        junta(m.pe, -eixos[m.faixas[0][0]].mean(axis=0)[0], e.apoio_pe)
        junta(m.topo, eixos[m.faixas[-1][-1]].mean(axis=0)[0], e.apoio_topo)
        if m.patamar:
            junta(m.patamar, eixos[m.faixas[1][-1]].mean(axis=0)[0], "Apoiado")
        return saida

    def _eixos(self, desl, fator: float) -> list:
        """Os eixos de cada elemento na face de cima: 1 em vermelho, 2 em verde e a normal em azul."""
        m = self.malha
        _c, eixos = vi.eixos_locais(m)
        p = self._sup.pontos.reshape(-1, 8, 3)[:, :4]
        lado = 0.45 * np.minimum(np.linalg.norm(p[:, 1] - p[:, 0], axis=1), np.linalg.norm(p[:, 3] - p[:, 0], axis=1))
        origem = p.mean(axis=1) + eixos[:, 2] * 0.004
        n = len(origem)
        saida = []
        for k, cor in enumerate(CORES_EIXOS):
            pts = np.concatenate([origem, origem + eixos[:, k] * lado[:, None]])
            saida.append(_ator(_malha_vtk(pts, np.column_stack([np.arange(n), np.arange(n) + n]), True), cor, 2.4))
        return saida

    def _centro(self, k: int) -> np.ndarray:
        return self._sup.pontos[8 * k:8 * k + 4].mean(axis=0)

    def _marcas(self) -> list:
        """Ponto e rótulo no máximo e no mínimo (do elemento nos esforços, do nó nos deslocamentos) e nos elementos que o
        clique marcou."""
        from vtkmodules.vtkRenderingCore import (
            vtkActor2D,
            vtkCoordinate,
            vtkPolyDataMapper2D,
            vtkTextActor,
        )
        m, r, o = self.malha, self.resultado, self.opcoes
        v = vi.valores_elementos(m, r, o.grandeza)
        nome = vi.GRANDEZAS[o.grandeza].nome
        marcas = [(self._centro(k), f"{nome} = {self.texto_do_valor(v[k])}") for k in o.marcados]
        nodal = vi.GRANDEZAS[o.grandeza].tipo == "deslocamento"
        c = vi.valores_nos(r, o.grandeza) if nodal else v
        if o.extremos and c.max() > c.min():
            for rotulo, k in (("máx", int(c.argmax())), ("mín", int(c.argmin()))):
                p = np.array(m.nos[k]) + (o.ampliacao * r.deslocamentos[k, :3] if o.deformada else 0.0) if nodal else \
                    self._centro(k)
                marcas.append((p, f"{rotulo} {self.texto_do_valor(c[k])}"))
        saida = []
        if marcas:
            pts = np.array([p for p, _t in marcas])
            poly = _malha_vtk(pts, np.arange(len(pts))[:, None])
            poly.SetVerts(poly.GetPolys())
            mapa = vtkPolyDataMapper2D()                     # em 2D: o ponto e o rótulo ficam sempre à frente da peça
            mapa.SetInputData(poly)
            no_mundo = vtkCoordinate()
            no_mundo.SetCoordinateSystemToWorld()
            mapa.SetTransformCoordinate(no_mundo)
            a = vtkActor2D()
            a.SetMapper(mapa)
            a.GetProperty().SetColor(1.0, 1.0, 1.0)
            a.GetProperty().SetPointSize(8)
            saida.append(a)
        for p, texto in marcas:
            ancora = vtkCoordinate()
            ancora.SetCoordinateSystemToWorld()
            ancora.SetValue(*p)
            t = vtkTextActor()
            t.SetInput(texto)
            c = t.GetPositionCoordinate()
            c.SetCoordinateSystemToViewport()
            c.SetReferenceCoordinate(ancora)
            c.SetValue(10, 10)
            self._estilo_do_texto(t.GetTextProperty())
            saida.append(t)
        return saida

    @staticmethod
    def _estilo_do_texto(tp) -> None:
        tp.SetFontFamilyToCourier()
        tp.SetFontSize(15)
        tp.BoldOn()
        tp.SetColor(1.0, 1.0, 1.0)
        tp.SetBackgroundColor(*COR_FUNDO_TQS)
        tp.SetBackgroundOpacity(0.80)

    # --- cursor -----------------------------------------------------------------------------------------------------
    def elemento_no_pixel(self, x: int, y: int) -> int | None:
        """O elemento da laje sob o pixel (VTK), ou None."""
        from vtkmodules.vtkRenderingCore import vtkCellPicker
        if self._sup is None or not self._atores:
            return None
        p = vtkCellPicker()
        p.SetTolerance(0.0005)
        p.PickFromListOn()
        for a in (*self._atores["laje"], *self._atores.get("viga", ())):
            p.AddPickList(a)
        if not p.Pick(x, y, 0.0, self.renderer.ren) or p.GetActor() is not self._atores["laje"][0] or p.GetCellId() < 0:
            return None
        return int(self._sup.elemento[p.GetCellId()])

    def descricao(self, k: int) -> str:
        g = vi.GRANDEZAS[self.opcoes.grandeza]
        v = vi.valores_elementos(self.malha, self.resultado, self.opcoes.grandeza)[k]
        return f"{g.nome} = {self.texto_do_valor(v)}\n{vi.nome_do_elemento(self.malha, k)}, elemento {k + 1}"

    def _apagar_dica(self) -> None:
        for a in (self._dica, self._realce):
            if a is not None:
                self.renderer.ren.RemoveActor(a)
        self._dica = self._realce = None

    def preselecionar_no_pixel(self, x: int | None, y: int | None = None) -> str:
        """O valor sob o cursor, com o elemento realçado; devolve o texto mostrado ("" = nenhum)."""
        from vtkmodules.vtkRenderingCore import vtkTextActor
        tinha = self._dica is not None
        self._apagar_dica()
        k = None
        if x is not None and self.valor_no_cursor and self.resultado is not None:
            k = self.elemento_no_pixel(x, y)
        if k is None:
            if tinha:
                self.renderer.desenhar()
            return ""
        texto = self.descricao(k)
        d = vtkTextActor()
        d.SetInput(texto)
        self._estilo_do_texto(d.GetTextProperty())
        largura, _altura = self.renderer.ren.GetSize()
        d.SetDisplayPosition(int(x) + 16, int(y) + 14)
        if x > 0.7 * largura:
            d.GetTextProperty().SetJustificationToRight()
            d.SetDisplayPosition(int(x) - 12, int(y) + 14)
        i = 8 * k
        realce = _ator(_malha_vtk(self._sup.pontos, np.array([[i, i + 1], [i + 1, i + 2], [i + 2, i + 3], [i + 3, i]]), True),
                       (1.0, 1.0, 1.0), 3.0)
        realce.GetMapper().SetResolveCoincidentTopologyToPolygonOffset()
        realce.GetMapper().SetRelativeCoincidentTopologyLineOffsetParameters(-4.0, -4.0)
        self._dica, self._realce = d, realce
        for a in (d, realce):
            a.PickableOff()
            self.renderer.ren.AddActor(a)
        self.renderer.desenhar()
        return texto

    def clicar(self, x: int, y: int, aditivo: bool = False) -> str:
        """O clique marca o elemento com o valor; de novo nele, desmarca."""
        k = self.elemento_no_pixel(x, y) if self.resultado is not None else None
        if k is None:
            return ""
        marcados = self.opcoes.marcados
        marcados.remove(k) if k in marcados else marcados.append(k)
        self.redesenhar()
        return str(k)

    def limpar_marcas(self) -> None:
        self.opcoes.marcados = []
        self.redesenhar()


