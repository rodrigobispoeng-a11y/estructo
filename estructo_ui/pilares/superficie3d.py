"""U.12a: superfície de interação N-Mx-My em 3D (VTK), com os pontos das combinações e as setas da 2ª ordem.

Pinta a `estructo.pilares.vista.CenaInteracao` (sem cálculo próprio). Eixos do desenho: x = My, y = Mx, z = N
(compressão para cima), normalizados pelo maior |M| e pela faixa de N da superfície para a forma ficar legível; os
rótulos dos eixos trazem os valores na unidade da tela. Reaproveita a janela do VTK do visualizador de blocos
(interator na tela, desenho fora da tela nos testes e nas capturas).
"""
from __future__ import annotations

import math

import numpy as np

from estructo.pilares.vista import CenaInteracao
from estructo_ui.blocos.vista3d_bloco import Vista3DBloco

COR_OK = (0.18, 0.49, 0.20)
COR_FORA = (0.78, 0.16, 0.16)
COR_SEGUNDA = (0.85, 0.56, 0.02)
COR_PLANO = (0.12, 0.50, 0.47)
COR_EIXO = (0.25, 0.28, 0.33)
# rampa de cor da superfície por N: tração (azul-acinzentado) → compressão (petróleo claro → areia)
RAMPA = ((0.00, (0.42, 0.55, 0.72)), (0.45, (0.55, 0.78, 0.76)), (0.75, (0.86, 0.88, 0.74)),
         (1.00, (0.93, 0.78, 0.56)))
ALTURA_N = 1.7                    # altura do desenho da faixa de N (o raio de M é 1)


def _rampa(s: float) -> tuple[float, float, float]:
    s = min(max(s, 0.0), 1.0)
    for (s0, c0), (s1, c1) in zip(RAMPA, RAMPA[1:]):
        if s <= s1:
            u = (s - s0) / (s1 - s0)
            return tuple(c0[k] + u * (c1[k] - c0[k]) for k in range(3))
    return RAMPA[-1][1]


class Vista3DInteracao(Vista3DBloco):
    """`mostrar_interacao(cena, ...)`; camadas: "superficie", "malha", "pontos", "setas", "plano"."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.camadas = {"superficie", "malha", "pontos", "setas", "plano"}
        self.cena_i: CenaInteracao | None = None
        self.selecionado: int | None = None
        self.curva_plano: tuple[np.ndarray, np.ndarray] | None = None
        self.fator = 1.0                         # kN → unidade da tela
        self.un_f, self.un_m = "kN", "kN·m"
        self.opacidade = 0.55

    def mostrar_interacao(self, cena: CenaInteracao | None, selecionado: int | None = None, curva_plano=None,
                          fator: float = 1.0, un_f: str = "kN", un_m: str = "kN·m") -> None:
        self.cena_i, self.selecionado, self.curva_plano = cena, selecionado, curva_plano
        self.fator, self.un_f, self.un_m = fator, un_f, un_m
        self.redesenhar()

    def redesenhar(self) -> None:
        self.ren.RemoveAllViewProps()
        if self.cena_i is not None:
            for a in self._atores_interacao(self.cena_i):
                self.ren.AddViewProp(a)
            if self._primeira:
                self.vista_iso()
                self._primeira = False
        self.desenhar()

    # ------------------------------------------------------------------ escala do desenho
    def _escala(self, cena: CenaInteracao):
        sm = 1.0 / max(cena.m_max, 1e-9)
        sn = ALTURA_N / max(cena.n_max - cena.n_min, 1e-9)
        n0 = cena.n_min

        def p(n, mx, my):
            return (my * sm, mx * sm, (n - n0) * sn)
        return p, sm, sn, n0

    def _atores_interacao(self, cena: CenaInteracao) -> list:
        from vtkmodules.vtkCommonCore import vtkPoints, vtkUnsignedCharArray
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkFiltersCore import vtkPolyDataNormals, vtkTubeFilter
        from vtkmodules.vtkFiltersSources import vtkArrowSource, vtkLineSource, vtkSphereSource
        from vtkmodules.vtkCommonTransforms import vtkTransform
        from vtkmodules.vtkFiltersGeneral import vtkTransformPolyDataFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper

        p, sm, sn, n0 = self._escala(cena)
        saida = []

        def ator(fonte, cor=None, opacidade=1.0, escalares=False):
            m = vtkPolyDataMapper()
            if isinstance(fonte, vtkPolyData):
                m.SetInputData(fonte)
            else:
                m.SetInputConnection(fonte.GetOutputPort())
            if not escalares:
                m.ScalarVisibilityOff()
            a = vtkActor()
            a.SetMapper(m)
            if cor is not None:
                a.GetProperty().SetColor(*cor)
            a.GetProperty().SetOpacity(opacidade)
            return a

        def polilinha(xyz, raio, cor, fechada=False, lados=10, opacidade=1.0):
            pts, linhas = vtkPoints(), vtkCellArray()
            idx = [pts.InsertNextPoint(*q) for q in xyz]
            if fechada:
                idx.append(idx[0])
            linhas.InsertNextCell(len(idx))
            for i in idx:
                linhas.InsertCellPoint(i)
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetLines(linhas)
            t = vtkTubeFilter()
            t.SetInputData(poly)
            t.SetRadius(raio)
            t.SetNumberOfSides(lados)
            return ator(t, cor, opacidade)

        def texto(q, s, cor=(0.15, 0.15, 0.15), tamanho=13, fundo=0.75, deslocamento=(0, 0), esquerda=False):
            t = vtkBillboardTextActor3D()
            t.SetInput(s)
            t.SetPosition(*q)
            t.SetDisplayOffset(*deslocamento)
            tp = t.GetTextProperty()
            tp.SetFontSize(tamanho)
            tp.SetColor(*cor)
            tp.SetBackgroundColor(1, 1, 1)
            tp.SetBackgroundOpacity(fundo)
            if esquerda:
                tp.SetJustificationToLeft()
            else:
                tp.SetJustificationToCentered()
            return t

        def seta(a, b, cor, raio_rel=1.0):
            v = [b[k] - a[k] for k in range(3)]
            comp = math.sqrt(sum(c * c for c in v))
            if comp < 1e-6:
                return None
            u = [c / comp for c in v]
            fonte = vtkArrowSource()
            ponta = min(0.06 / comp, 0.45)
            fonte.SetTipLength(ponta)
            fonte.SetTipRadius(0.022 * raio_rel / comp)
            fonte.SetShaftRadius(0.008 * raio_rel / comp)
            fonte.SetTipResolution(20)
            fonte.SetShaftResolution(12)
            tr = vtkTransform()
            tr.Translate(*a)
            eixo = (0.0, -u[2], u[1])
            s = math.sqrt(eixo[1] ** 2 + eixo[2] ** 2)
            if s > 1e-9:
                tr.RotateWXYZ(math.degrees(math.atan2(s, u[0])), 0.0, eixo[1] / s, eixo[2] / s)
            elif u[0] < 0:
                tr.RotateWXYZ(180.0, 0, 0, 1)
            tr.Scale(comp, comp, comp)
            f = vtkTransformPolyDataFilter()
            f.SetTransform(tr)
            f.SetInputConnection(fonte.GetOutputPort())
            return ator(f, cor)

        malha = cena.malha
        nth, nt = malha.shape[:2]
        if "superficie" in self.camadas:
            pts, quads = vtkPoints(), vtkCellArray()
            cores = vtkUnsignedCharArray()
            cores.SetNumberOfComponents(3)
            for i in range(nth):
                for j in range(nt):
                    pts.InsertNextPoint(*p(*malha[i, j]))
                    c = _rampa((malha[i, j, 0] - n0) * sn / ALTURA_N)
                    cores.InsertNextTuple3(*(int(255 * x) for x in c))
            for i in range(nth):
                i1 = (i + 1) % nth
                for j in range(nt - 1):
                    quads.InsertNextCell(4)
                    for q in (i * nt + j, i1 * nt + j, i1 * nt + j + 1, i * nt + j + 1):
                        quads.InsertCellPoint(q)
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetPolys(quads)
            poly.GetPointData().SetScalars(cores)
            nrm = vtkPolyDataNormals()
            nrm.SetInputData(poly)
            nrm.SplittingOff()
            nrm.ConsistencyOn()
            a = ator(nrm, None, self.opacidade, escalares=True)
            a.GetProperty().SetSpecular(0.25)
            a.GetProperty().SetSpecularPower(30)
            a.GetProperty().BackfaceCullingOff()
            saida.append(a)
        if "malha" in self.camadas:
            for i in range(0, nth, max(nth // 12, 1)):         # meridianos
                saida.append(polilinha([p(*malha[i, j]) for j in range(nt)], 0.0035, COR_EIXO, opacidade=0.35))
            for j in range(0, nt, max(nt // 8, 1)):            # paralelos (planos de ruína com o mesmo t)
                saida.append(polilinha([p(*malha[i, j]) for i in range(nth)], 0.0035, COR_EIXO, True,
                                       opacidade=0.35))
        # eixos: N vertical pelo centro, Mx e My no plano N = 0
        z0 = p(0.0, 0.0, 0.0)[2]
        topo = ALTURA_N * 1.12
        saida.append(polilinha([(0, 0, -0.08), (0, 0, topo)], 0.006, COR_EIXO))
        saida.append(polilinha([(-1.25, 0, z0), (1.25, 0, z0)], 0.006, COR_EIXO))
        saida.append(polilinha([(0, -1.25, z0), (0, 1.25, z0)], 0.006, COR_EIXO))
        f = self.fator
        saida.append(texto((0, 0, topo + 0.08), f"N ({self.un_f}), compressão +", tamanho=14))
        saida.append(texto((1.38, 0, z0), f"My ({self.un_m})", tamanho=14))
        saida.append(texto((0, 1.38, z0), f"Mx ({self.un_m})", tamanho=14))
        fmt = lambda v: f"{v:,.0f}".replace(",", " ")
        saida.append(texto((0.0, 0.0, ALTURA_N), f"Nmáx {fmt(cena.n_max * f)}", tamanho=11, deslocamento=(10, 4),
                           esquerda=True))
        saida.append(texto((0.0, 0.0, 0.0), f"Nmín {fmt(cena.n_min * f)}", tamanho=11, deslocamento=(10, -14),
                           esquerda=True))
        saida.append(texto((1.0, 0, z0), fmt(cena.m_max * f), tamanho=11, deslocamento=(0, -18)))
        saida.append(texto((0, 1.0, z0), fmt(cena.m_max * f), tamanho=11, deslocamento=(0, -18)))
        if "plano" in self.camadas and self.curva_plano is not None and self.selecionado is not None:
            sel = cena.pontos[self.selecionado]
            mx, my = self.curva_plano
            if mx.size:
                saida.append(polilinha([p(sel.n, a, b) for a, b in zip(mx, my)], 0.012, COR_PLANO))
        for k, q in enumerate(cena.pontos):
            if not (cena.n_min - 0.2 * abs(cena.n_min) <= q.n <= 1.2 * cena.n_max):
                continue
            cor = COR_OK if q.ok else COR_FORA
            if "setas" in self.camadas and q.tem_segunda_ordem:
                a = seta(p(q.n, q.mx1, q.my1), p(q.n, q.mx, q.my), COR_SEGUNDA)
                if a is not None:
                    saida.append(a)
                esf = vtkSphereSource()
                esf.SetCenter(*p(q.n, q.mx1, q.my1))
                esf.SetRadius(0.018)
                saida.append(ator(esf, (0.55, 0.55, 0.55)))
            if "pontos" in self.camadas:
                esf = vtkSphereSource()
                esf.SetCenter(*p(q.n, q.mx, q.my))
                esf.SetRadius(0.034 if k == self.selecionado else 0.026)
                esf.SetThetaResolution(24)
                esf.SetPhiResolution(16)
                saida.append(ator(esf, cor))
                if math.isfinite(q.aproveitamento):
                    rot = f"{q.nome}  {q.aproveitamento:.2f}".replace(".", ",")
                else:
                    rot = f"{q.nome}  N > Nmáx"
                sel = k == self.selecionado
                saida.append(texto(p(q.n, q.mx, q.my), rot, cor, 13 if sel else 11, 0.85 if sel else 0.6,
                                   (12, 6), esquerda=True))
        return saida

    def vista_iso(self) -> None:
        cam = self.ren.GetActiveCamera()
        self.ren.ResetCamera()
        foco = cam.GetFocalPoint()
        d = cam.GetDistance()
        cam.SetViewUp(0, 0, 1)
        cam.SetPosition(foco[0] + 0.85 * d, foco[1] - 0.70 * d, foco[2] + 0.42 * d)
        self.ren.ResetCamera()
        cam.Zoom(1.25)
