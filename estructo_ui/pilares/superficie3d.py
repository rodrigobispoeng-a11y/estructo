"""U.12a: superfície de interação N-Mx-My em 3D (VTK), com os pontos das combinações e as setas da 2ª ordem.

Pinta a `estructo.pilares.vista.CenaInteracao` (sem cálculo próprio). U.12g (pedido do Eng. Rodrigo, 13/11): dois
modos, "envoltoria" (superfície colorida por N, translúcida pelo critério `pilares_opacidade_superficie`, 14/11 com o mapa do critério `pilares_mapa_cores_superficie`, malha
branca) e "combinacao" (superfície cinza translúcida com os planos de corte Mx-My no N da combinação, N-Mx e N-My
preenchidos); eixos em setas coloridas e cubo de orientação no canto. Eixos do desenho: x = My, y = Mx, z = N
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


COR_N, COR_MX, COR_MY = (0.58, 0.22, 0.55), (0.86, 0.42, 0.17), (0.16, 0.55, 0.80)
COR_CORTE = (0.25, 0.32, 0.85)
MODOS = ("envoltoria", "combinacao")
CUBO_FACES = (("XPlus", "+My"), ("XMinus", "-My"), ("YPlus", "+Mx"), ("YMinus", "-Mx"), ("ZPlus", "+N"),
              ("ZMinus", "-N"))


# pedido do Eng. Rodrigo (14/11): linhas da malha da superfície em cinza médio no tema claro e cinza claro no escuro;
# no escuro o fundo da vista acompanha o tema para as linhas claras aparecerem
COR_MALHA = {"claro": (0.50, 0.51, 0.53), "escuro": (0.78, 0.80, 0.83)}


def _escuro() -> bool:
    from estructo_ui.tema import tema_atual
    return tema_atual() == "escuro"


def _rgb(hexa: str) -> tuple[float, float, float]:
    return tuple(int(hexa[k:k + 2], 16) / 255 for k in (1, 3, 5))


def cor_malha() -> tuple[float, float, float]:
    return COR_MALHA["escuro" if _escuro() else "claro"]


class Vista3DInteracao(Vista3DBloco):
    """`mostrar_interacao(cena, ...)`; camadas: "superficie", "malha", "pontos", "setas", "plano" (Mx-My no N),
    "plano_nmx", "plano_nmy"; `modo` em `MODOS`; `mapa`: `pyqtgraph.ColorMap` da envoltória."""

    def __init__(self, parent=None, mapa=None) -> None:
        super().__init__(parent)
        self.camadas = {"superficie", "malha", "pontos", "setas", "plano"}
        self.modo = "envoltoria"
        if mapa is None:
            from estructo_ui.pilares import mapas_cores
            mapa = mapas_cores.mapa(mapas_cores.indice_do_criterio(chave="pilares_mapa_cores_superficie"))
        self.mapa = mapa
        self.ren.GradientBackgroundOff()
        self._aplicar_fundo()
        self._montar_cubo()
        self.cena_i: CenaInteracao | None = None
        self.selecionado: int | None = None
        self.curva_plano: tuple[np.ndarray, np.ndarray] | None = None
        self.fator = 1.0                         # kN → unidade da tela
        self.un_f, self.un_m = "kN", "kN·m"
        # pedido do Eng. Rodrigo (14/11): superfície da envoltória translúcida, opacidade pelo critério
        # `pilares_opacidade_superficie` e ajustável na janela. Sem depth peeling: no desenho fora da tela ele apaga a
        # superfície translúcida inteira; a mistura simples basta para uma superfície fechada
        from estructo.criterios import valor_efetivo
        self.opacidade = float(valor_efetivo("pilares_opacidade_superficie", (), "NBR 6118:2023 + Emenda 2026").valor)

    def mostrar_interacao(self, cena: CenaInteracao | None, selecionado: int | None = None, curva_plano=None,
                          fator: float = 1.0, un_f: str = "kN", un_m: str = "kN·m") -> None:
        self.cena_i, self.selecionado, self.curva_plano = cena, selecionado, curva_plano
        self.fator, self.un_f, self.un_m = fator, un_f, un_m
        self.redesenhar()

    def _aplicar_fundo(self) -> None:
        from estructo_ui.tema import CORES
        self.ren.SetBackground(*(_rgb(CORES.fundo_vista) if _escuro() else (1.0, 1.0, 1.0)))

    def redesenhar(self) -> None:
        self._aplicar_fundo()
        self.ren.RemoveAllViewProps()
        if self.cena_i is not None:
            for a in self._atores_interacao(self.cena_i):
                self.ren.AddViewProp(a)
            if self._primeira:
                self.vista_iso()
                self._primeira = False
        self.desenhar()

    # ------------------------------------------------------------------ cubo de orientação
    def _montar_cubo(self) -> None:
        """Cubo no canto superior direito, num renderizador próprio que segue a direção da câmera principal (vale
        também no desenho fora da tela das capturas, onde não há interator para um widget de orientação)."""
        from vtkmodules.vtkRenderingAnnotation import vtkAnnotatedCubeActor
        from vtkmodules.vtkRenderingCore import vtkRenderer

        cubo = vtkAnnotatedCubeActor()
        # vtkVectorText só tem ASCII: sinais com "+" e "-" (o "−" tipográfico some e inverteria a leitura)
        for face, txt in CUBO_FACES:
            getattr(cubo, f"Set{face}FaceText")(txt)
        cubo.SetFaceTextScale(0.30)
        # 14/11 (pedido do Eng. Rodrigo, referência: ViewCube do AutoCAD): cubo cinza claro e fosco, arestas cinza,
        # letras planas em cinza-escuro e anel de bússola cinza embaixo com as direções dos momentos
        prop = cubo.GetCubeProperty()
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
        bussola = self._bussola()
        self.ren_cubo = vtkRenderer()
        self.ren_cubo.SetViewport(0.77, 0.66, 0.99, 0.99)
        self.ren_cubo.SetLayer(1)
        self.ren_cubo.InteractiveOff()
        self.ren_cubo.AddViewProp(cubo)
        for a in bussola:
            self.ren_cubo.AddViewProp(a)
        self.janela.SetNumberOfLayers(2)
        self.janela.AddRenderer(self.ren_cubo)
        self.ren.GetActiveCamera().AddObserver("ModifiedEvent", lambda *_: self._seguir_camera())

    @staticmethod
    def _bussola() -> list:
        """Anel achatado sob o cubo (como a bússola do ViewCube) com as direções +My, -My, +Mx e -Mx deitadas nele."""
        from vtkmodules.vtkCommonTransforms import vtkTransform
        from vtkmodules.vtkFiltersGeneral import vtkTransformPolyDataFilter
        from vtkmodules.vtkFiltersSources import vtkDiskSource
        from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper
        from vtkmodules.vtkRenderingFreeType import vtkVectorText

        z = -0.62
        anel = vtkDiskSource()
        anel.SetInnerRadius(0.92)
        anel.SetOuterRadius(1.36)
        anel.SetCircumferentialResolution(96)
        t = vtkTransform()
        t.Translate(0, 0, z)
        f = vtkTransformPolyDataFilter()
        f.SetInputConnection(anel.GetOutputPort())
        f.SetTransform(t)
        m = vtkPolyDataMapper()
        m.SetInputConnection(f.GetOutputPort())
        a = vtkActor()
        a.SetMapper(m)
        pa = a.GetProperty()
        pa.SetColor(0.42, 0.45, 0.49)
        pa.SetAmbient(0.7)
        pa.SetDiffuse(0.3)
        pa.SetOpacity(0.85)
        saida = [a]
        # (texto, ângulo da direção no plano, giro do texto para ficar tangente e legível de fora)
        for txt, ang in (("+My", 0.0), ("+Mx", 90.0), ("-My", 180.0), ("-Mx", 270.0)):
            vt = vtkVectorText()
            vt.SetText(txt)
            tt = vtkTransform()
            r = 1.14
            tt.Translate(r * math.cos(math.radians(ang)), r * math.sin(math.radians(ang)), z + 0.01)
            tt.RotateZ(ang + 90.0)          # topo das letras para o centro, legível de fora
            tt.Scale(0.24, 0.24, 0.24)
            tt.Translate(-0.75 if len(txt) == 3 else -0.5, -0.5, 0)       # centra o texto (~1,5 × 1 unidades)
            ft = vtkTransformPolyDataFilter()
            ft.SetInputConnection(vt.GetOutputPort())
            ft.SetTransform(tt)
            mt = vtkPolyDataMapper()
            mt.SetInputConnection(ft.GetOutputPort())
            at = vtkActor()
            at.SetMapper(mt)
            at.GetProperty().SetColor(0.96, 0.97, 0.98)
            at.GetProperty().SetAmbient(1.0)
            at.GetProperty().SetDiffuse(0.0)
            saida.append(at)
        return saida

    def _seguir_camera(self) -> None:
        cam, c2 = self.ren.GetActiveCamera(), self.ren_cubo.GetActiveCamera()
        pos, foco = np.array(cam.GetPosition()), np.array(cam.GetFocalPoint())
        d = pos - foco
        n = float(np.linalg.norm(d)) or 1.0
        c2.SetFocalPoint(0.0, 0.0, 0.0)
        c2.SetPosition(*(d / n * 4.9))
        c2.SetViewUp(*cam.GetViewUp())
        self.ren_cubo.ResetCameraClippingRange()

    def desenhar(self) -> None:
        self._seguir_camera()
        super().desenhar()

    def _cor_n(self, s: float) -> tuple[float, float, float]:
        """Cor da envoltória pelo N normalizado (0 = Nmín, tração; 1 = Nmáx), pelo mapa do critério."""
        s = min(max(s, 0.0), 1.0)
        if self.modo != "envoltoria" or self.mapa is None:
            return _rampa(s)
        r, g, b, _ = self.mapa.map(s, mode="float")
        return float(r), float(g), float(b)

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

        escuro = _escuro()

        def texto(q, s, cor=None, tamanho=13, fundo=0.75, deslocamento=(0, 0), esquerda=False):
            if cor is None:
                cor = (0.88, 0.90, 0.93) if escuro else (0.15, 0.15, 0.15)
            t = vtkBillboardTextActor3D()
            t.SetInput(s)
            t.SetPosition(*q)
            t.SetDisplayOffset(*deslocamento)
            tp = t.GetTextProperty()
            tp.SetFontSize(tamanho)
            tp.SetColor(*cor)
            from estructo_ui.tema import CORES
            tp.SetBackgroundColor(*(_rgb(CORES.fundo_vista) if escuro else (1, 1, 1)))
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
        envoltoria = self.modo == "envoltoria"
        pts, quads = vtkPoints(), vtkCellArray()
        cores = vtkUnsignedCharArray()
        cores.SetNumberOfComponents(3)
        for i in range(nth):
            for j in range(nt):
                pts.InsertNextPoint(*p(*malha[i, j]))
                c = self._cor_n((malha[i, j, 0] - n0) * sn / ALTURA_N)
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
        if "superficie" in self.camadas:
            nrm = vtkPolyDataNormals()
            nrm.SetInputData(poly)
            nrm.SplittingOff()
            nrm.ConsistencyOn()
            if envoltoria:
                a = ator(nrm, None, self.opacidade, escalares=True)
                a.GetProperty().SetAmbient(0.25)
                a.GetProperty().SetDiffuse(0.8)
                a.GetProperty().SetSpecular(0.15)
            else:
                a = ator(nrm, (0.86, 0.87, 0.88), 0.28)
                a.GetProperty().SetSpecular(0.1)
            a.GetProperty().SetSpecularPower(30)
            a.GetProperty().BackfaceCullingOff()
            if "malha" in self.camadas:              # malha da discretização, como no TQS
                prop = a.GetProperty()
                prop.EdgeVisibilityOn()
                prop.SetEdgeColor(*cor_malha())
                prop.SetLineWidth(1.0)
            saida.append(a)
        elif "malha" in self.camadas:
            for i in range(0, nth, max(nth // 12, 1)):         # meridianos
                saida.append(polilinha([p(*malha[i, j]) for j in range(nt)], 0.0035, cor_malha(), opacidade=0.6))
            for j in range(0, nt, max(nt // 8, 1)):            # paralelos (planos de ruína com o mesmo t)
                saida.append(polilinha([p(*malha[i, j]) for i in range(nth)], 0.0035, cor_malha(), True,
                                       opacidade=0.35))

        def corte(origem, normal, cor, opacidade=0.42):
            """Seção plana da superfície (vtkCutter), preenchida e com o contorno."""
            from vtkmodules.vtkCommonDataModel import vtkPlane
            from vtkmodules.vtkFiltersCore import vtkCutter, vtkStripper
            from vtkmodules.vtkFiltersGeneral import vtkContourTriangulator

            pl = vtkPlane()
            pl.SetOrigin(*origem)
            pl.SetNormal(*normal)
            cut = vtkCutter()
            cut.SetInputData(poly)
            cut.SetCutFunction(pl)
            est = vtkStripper()
            est.SetInputConnection(cut.GetOutputPort())
            est.Update()
            if est.GetOutput().GetNumberOfPoints() < 3:
                return
            tri = vtkContourTriangulator()
            tri.SetInputConnection(est.GetOutputPort())
            saida.append(ator(tri, cor, opacidade))
            tubo = vtkTubeFilter()
            tubo.SetInputConnection(est.GetOutputPort())
            tubo.SetRadius(0.006)
            tubo.SetNumberOfSides(8)
            saida.append(ator(tubo, cor))

        sel = cena.pontos[self.selecionado] if self.selecionado is not None and cena.pontos else None
        if not envoltoria:
            if "plano" in self.camadas and sel is not None and cena.n_min < sel.n < cena.n_max:
                corte((0.0, 0.0, p(sel.n, 0.0, 0.0)[2]), (0.0, 0.0, 1.0), COR_CORTE, 0.5)
            if "plano_nmx" in self.camadas:            # My = 0: plano N-Mx (x do desenho = My)
                corte((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), COR_MX, 0.18)
            if "plano_nmy" in self.camadas:            # Mx = 0: plano N-My
                corte((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), COR_MY, 0.18)
        elif "plano" in self.camadas and self.curva_plano is not None and sel is not None:
            mx, my = self.curva_plano
            if mx.size:
                saida.append(polilinha([p(sel.n, a, b) for a, b in zip(mx, my)], 0.010, (0.15, 0.15, 0.15)))
        # eixos em setas coloridas a partir da origem (N = 0, M = 0), como no TQS
        z0 = p(0.0, 0.0, 0.0)[2]
        topo = ALTURA_N * 1.12
        for b_, cor in (((0.0, 0.0, topo), COR_N), ((1.35, 0.0, z0), COR_MY), ((0.0, 1.35, z0), COR_MX)):
            s_ = seta((0.0, 0.0, z0), b_, cor, raio_rel=1.6)
            if s_ is not None:
                saida.append(s_)
        f = self.fator
        saida.append(texto((0, 0, topo + 0.10), f"N ({self.un_f}), compressão +", COR_N, tamanho=14))
        saida.append(texto((1.47, 0, z0), f"My ({self.un_m})", COR_MY, tamanho=14, deslocamento=(0, -16)))
        saida.append(texto((0, 1.47, z0), f"Mx ({self.un_m})", COR_MX, tamanho=14, deslocamento=(0, 12)))
        fmt = lambda v: f"{v:,.0f}".replace(",", " ")
        saida.append(texto((0.0, 0.0, ALTURA_N), f"Nmáx {fmt(cena.n_max * f)}", tamanho=11, deslocamento=(10, 4),
                           esquerda=True))
        saida.append(texto((0.0, 0.0, 0.0), f"Nmín {fmt(cena.n_min * f)}", tamanho=11, deslocamento=(10, -14),
                           esquerda=True))
        saida.append(texto((1.0, 0, z0), fmt(cena.m_max * f), tamanho=11, deslocamento=(0, -18)))
        saida.append(texto((0, 1.0, z0), fmt(cena.m_max * f), tamanho=11, deslocamento=(0, -18)))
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
