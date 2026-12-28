"""Q.8a: vista 3D do bloco isolado (VTK). Pinta a `estructo.fundacoes.blocos.vista.CenaBloco`: bloco transparente,
pilares e estacas em cinza, barras da treliça como tubos (vermelho comprimido, azul tracionado, espessura ∝ |F|),
setas das cargas e reações e rótulos de força. Na tela usa o interator do VTK (órbita com o botão esquerdo, zoom na
roda); sem OpenGL na tela (testes, capturas) desenha fora da tela, e `imagem()` devolve o quadro como QImage.

Q.8b7: clique (sem arrastar) numa barra escolhe a barra (`barraClicada`, com o BarraCena.nome); a procura é na
projeção da tela, distância do clique ao segmento da barra em pixels (`barra_em`).
"""
from __future__ import annotations

import math
from contextlib import contextmanager

import vtkmodules.vtkRenderingOpenGL2  # noqa: F401  (fábrica do OpenGL antes de criar janelas)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from estructo import unidades as un
from estructo.fundacoes.blocos import vista as vb
from estructo_ui.observadores_vtk import fraco, soltar_na_destruicao
from estructo_ui.tema import CORES, rgb

COR_CARGA = (0.93, 0.62, 0.20)
COR_REACAO = (0.20, 0.62, 0.40)
# Q.8b5: tipo dos nós (22.3.2), na esfera do nó: CCC só bielas, CCT um tirante, CTT dois ou mais
COR_NO = {"CCC": (0.80, 0.18, 0.15), "CCT": (0.93, 0.55, 0.12), "CTT": (0.13, 0.40, 0.80)}
COR_NO_FALHA = (0.75, 0.05, 0.05)


# item 11 do 3º ranking de desempenho (13/12/2026): dentro de `desenho_adiado`, as vistas que pedem um quadro só o
# guardam aqui, e cada uma desenha uma vez ao sair (o Calcular da calculadora de bloco desenhava o 3D duas vezes: na
# montagem do visualizador e de novo ao repor as camadas e a aba de antes; o quadro que fica é o mesmo, o do fim)
_ADIADAS: list | None = None


@contextmanager
def desenho_adiado():
    """Junta os quadros pedidos dentro do bloco num só por vista, desenhado ao sair, com a cena do fim."""
    global _ADIADAS
    if _ADIADAS is not None:                     # já dentro de outro: o de fora desenha
        yield
        return
    _ADIADAS = []
    try:
        yield
    finally:
        pendentes, _ADIADAS = _ADIADAS, None
        import shiboken6
        for vista in pendentes:
            if shiboken6.isValid(vista):
                vista.desenhar()


def _tela_tem_opengl() -> bool:
    return QGuiApplication.platformName() not in ("offscreen", "minimal", "")


class Vista3DBloco(QWidget):
    ROTULOS_CUBO: dict | None = None             # nomes das faces do cubo de navegação (None: Topo, Frente...)

    barraClicada = Signal(str)
    TOLERANCIA_PX = 7.0
    ARRASTO_PX = 3

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from vtkmodules.vtkRenderingCore import vtkRenderer
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        self.na_tela = _tela_tem_opengl()
        if self.na_tela:
            import vtkmodules.qt
            vtkmodules.qt.PyQtImpl = "PySide6"
            from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
            from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
            self.interator = QVTKRenderWindowInteractor(self)
            self.janela = self.interator.GetRenderWindow()
            self.janela.SetMultiSamples(8)
            self.interator.SetInteractorStyle(vtkInteractorStyleTrackballCamera())
            coluna.addWidget(self.interator, 1)
        else:
            from vtkmodules.vtkRenderingCore import vtkRenderWindow
            self.interator = None
            self.janela = vtkRenderWindow()
            self.janela.SetOffScreenRendering(1)
            self.janela.SetSize(800, 600)
            aviso = QLabel("Vista 3D sem OpenGL nesta tela (desenho fora da tela)")
            aviso.setObjectName("avisoSemOpenGL")
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            coluna.addWidget(aviso, 1)
        self.ren = vtkRenderer()
        self.ren.SetBackground(*rgb(CORES.bloco_3d_fundo_topo))      # Q.8b9: cores do tema
        self.ren.SetBackground2(*rgb(CORES.bloco_3d_fundo_base))
        self.ren.GradientBackgroundOn()
        # regra 14 (Eng. Rodrigo, 27/11/2026: o estilo do Trimble em TODA vista 3D): no claro, os tokens do fundo são o
        # #EEEEEE do Trimble (topo = base, sem degradê); a luz única presa à câmera e o concreto com o material medido
        from estructo_ui.vista3d.renderer_vtk import luz_trimble
        luz_trimble(self.ren)
        self.janela.AddRenderer(self.ren)
        # cubo de navegação: o modelo único de todas as janelas 3D (Eng. Rodrigo, 26/11/2026)
        from estructo_ui.vista3d.cubo_navegacao import CuboNavegacao
        self.cubo_navegacao = CuboNavegacao(self.janela, self.ren, self.interator, rotulos=self.ROTULOS_CUBO,
                                            widget=self.interator or self)
        self.cena: vb.CenaBloco | None = None
        self.camadas = {"bielas", "tirantes", "nodal", "rotulos", "setas", "tipo_nos", "triedro"}
        self.transparencia = 0.82
        self.destaque: str | None = None          # P.12d1: barra escolhida na tabela (BarraCena.nome)
        self.rotulos_so_destaque = False
        # Q.8b5: id do nó → (classe CCC/CCT/CTT, taxa σ/limite ou None), da verificação dos nós (`nos.verificar`)
        self.classes_nos: dict[str, tuple[str, float | None]] = {}
        self._primeira = True
        self._barras_visiveis: list[tuple[str, tuple, tuple]] = []   # (nome, a, b) das barras desenhadas
        self._aperto: tuple[int, int] | None = None
        if self.interator is not None:
            # prioridade abaixo do cubo de navegação (10): o clique no cubo não chega aqui
            self.interator.AddObserver("LeftButtonPressEvent", fraco(self._aperta), 5.0)
            self.interator.AddObserver("LeftButtonReleaseEvent", fraco(self._solta), 5.0)
            soltar_na_destruicao(self.interator)

    # ------------------------------------------------------------------ escolha de barra (Q.8b7)
    def _aperta(self, obj, _evento) -> None:
        self._aperto = tuple(obj.GetEventPosition())

    def _solta(self, obj, _evento) -> None:
        if self._aperto is None:
            return
        x, y = obj.GetEventPosition()
        x0, y0 = self._aperto
        self._aperto = None
        if abs(x - x0) > self.ARRASTO_PX or abs(y - y0) > self.ARRASTO_PX:
            return                                          # foi órbita, não clique
        nome = self.barra_em(x, y)
        if nome is not None:
            self.barraClicada.emit(nome)

    def _na_tela(self, p) -> tuple[float, float]:
        from vtkmodules.vtkRenderingCore import vtkCoordinate
        c = vtkCoordinate()
        c.SetCoordinateSystemToWorld()
        c.SetValue(*p)
        x, y = c.GetComputedDoubleDisplayValue(self.ren)
        return x, y

    def ponto_na_tela(self, p) -> tuple[float, float]:
        """Pixel do VTK (origem embaixo à esquerda) de um ponto do modelo."""
        return self._na_tela(p)

    def barra_em(self, x: float, y: float) -> str | None:
        """Barra desenhada mais perto do pixel (x, y) do VTK, até `TOLERANCIA_PX`; None se nenhuma."""
        melhor, nome_melhor = self.TOLERANCIA_PX, None
        for nome, a, b in self._barras_visiveis:
            ax, ay = self._na_tela(a)
            bx, by = self._na_tela(b)
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
            d = math.hypot(x - (ax + t * dx), y - (ay + t * dy))
            if d <= melhor:
                melhor, nome_melhor = d, nome
        return nome_melhor

    # ------------------------------------------------------------------ montagem dos atores
    def mostrar(self, cena: vb.CenaBloco | None) -> None:
        self.cena = cena
        self.redesenhar()

    def redesenhar(self) -> None:
        self.ren.RemoveAllViewProps()
        if self.cena is not None:
            for a in self._atores(self.cena):
                self.ren.AddViewProp(a)
            if self._primeira:
                self.vista_iso()
                self._primeira = False
        self.desenhar()

    def _atores(self, cena: vb.CenaBloco) -> list:
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkFiltersCore import vtkTubeFilter
        from vtkmodules.vtkFiltersModeling import vtkLinearExtrusionFilter
        from vtkmodules.vtkFiltersSources import vtkArrowSource, vtkLineSource
        from vtkmodules.vtkCommonTransforms import vtkTransform
        from vtkmodules.vtkFiltersGeneral import vtkTransformPolyDataFilter
        from vtkmodules.vtkRenderingCore import vtkActor, vtkBillboardTextActor3D, vtkPolyDataMapper

        from estructo_ui.vista3d.renderer_vtk import material_concreto_trimble

        def ator(fonte_ou_poly, cor, opacidade=1.0):
            m = vtkPolyDataMapper()
            if isinstance(fonte_ou_poly, vtkPolyData):
                m.SetInputData(fonte_ou_poly)
            else:
                m.SetInputConnection(fonte_ou_poly.GetOutputPort())
            a = vtkActor()
            a.SetMapper(m)
            a.GetProperty().SetColor(*cor)
            a.GetProperty().SetOpacity(opacidade)
            return a

        def concreto(a):
            pr = a.GetProperty()
            material_concreto_trimble(pr, pr.GetColor())
            return a

        def prisma(contorno, z0, z1):
            pts, poly_c = vtkPoints(), vtkCellArray()
            poly_c.InsertNextCell(len(contorno))
            for x, y in contorno:
                poly_c.InsertCellPoint(pts.InsertNextPoint(x, y, z0))
            p = vtkPolyData()
            p.SetPoints(pts)
            p.SetPolys(poly_c)
            ext = vtkLinearExtrusionFilter()
            ext.SetInputData(p)
            ext.SetExtrusionTypeToNormalExtrusion()
            ext.SetVector(0, 0, 1)
            ext.SetScaleFactor(z1 - z0)
            ext.CappingOn()
            return ext

        def tubo(a, b, raio, lados=16):
            ln = vtkLineSource()
            ln.SetPoint1(*a)
            ln.SetPoint2(*b)
            t = vtkTubeFilter()
            t.SetInputConnection(ln.GetOutputPort())
            t.SetRadius(raio)
            t.SetNumberOfSides(lados)
            t.CappingOn()
            return t

        def seta(p, v, comprimento):
            n = math.sqrt(sum(c * c for c in v))
            if n < 1e-9:
                return None
            u = [c / n for c in v]
            inicio = [p[k] - u[k] * comprimento for k in range(3)]
            fonte = vtkArrowSource()
            fonte.SetTipLength(0.25)
            fonte.SetShaftRadius(0.04)
            fonte.SetTipRadius(0.10)
            # a seta do VTK vai de (0,0,0) a (1,0,0): girar +x para u e escalar
            tr = vtkTransform()
            tr.Translate(*inicio)
            eixo = (0.0, -u[2], u[1])                   # x × u
            s = math.sqrt(eixo[1] ** 2 + eixo[2] ** 2)
            ang = math.degrees(math.atan2(s, u[0]))
            if s > 1e-9:
                tr.RotateWXYZ(ang, 0.0, eixo[1] / s, eixo[2] / s)
            elif u[0] < 0:
                tr.RotateWXYZ(180.0, 0, 0, 1)
            tr.Scale(comprimento, comprimento, comprimento)
            f = vtkTransformPolyDataFilter()
            f.SetTransform(tr)
            f.SetInputConnection(fonte.GetOutputPort())
            return f

        def texto(p, s, cor=(0.15, 0.15, 0.15), tamanho=13):
            t = vtkBillboardTextActor3D()
            t.SetInput(s)
            t.SetPosition(*p)
            tp = t.GetTextProperty()
            tp.SetFontSize(tamanho)
            tp.SetColor(*cor)
            tp.SetBackgroundColor(1, 1, 1)
            tp.SetBackgroundOpacity(0.75)
            tp.SetJustificationToCentered()
            return t

        xs = [x for p in cena.prismas for x, _ in p.contorno]
        ys = [y for p in cena.prismas for _, y in p.contorno]
        dim = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
        saida = []
        for p in cena.prismas:
            if p.tipo == "bloco":
                saida.append(concreto(ator(prisma(p.contorno, p.z0, p.z1), rgb(CORES.bloco_3d_concreto),
                                           1.0 - self.transparencia)))
            else:
                saida.append(concreto(ator(prisma(p.contorno, p.z0, p.z1), rgb(CORES.bloco_3d_pilar), 0.55)))
        for c in cena.cilindros:
            saida.append(concreto(ator(tubo(c.a, c.b, c.raio, 32), rgb(CORES.bloco_3d_estaca), 0.45)))
        r_max = 0.018 * dim
        tipos = {"biela": "bielas", "tirante": "tirantes", "superior": "tirantes", "arranque": "tirantes",
                 "suspensao": "tirantes", "nodal": "nodal"}
        self._barras_visiveis = []
        for b in cena.barras:
            if tipos.get(b.tipo, "bielas") not in self.camadas or abs(b.forca) < 1e-6:
                continue
            if b.tipo != "nodal":
                self._barras_visiveis.append((b.nome, b.a, b.b))
            escolhida = self.destaque is not None and b.nome == self.destaque
            raio = r_max * vb.espessura(b.forca, cena.fmax) * (1.6 if escolhida else 1.0)
            # P.12d1: com uma barra escolhida, as outras ficam esmaecidas
            opacidade = 1.0 if self.destaque is None or escolhida else 0.25
            saida.append(ator(tubo(b.a, b.b, raio), vb.cor_forca(b.forca, cena.fmax), opacidade))
            # rótulo nos tirantes (todos) e nas bielas mais carregadas, para não encobrir o desenho
            limite = 0.05 if b.tipo != "biela" else 0.6
            pelo_criterio = abs(b.forca) >= limite * cena.fmax and not self.rotulos_so_destaque
            if "rotulos" in self.camadas and (escolhida or pelo_criterio) and b.tipo != "nodal":
                meio = tuple((b.a[k] + b.b[k]) / 2 for k in range(3))
                saida.append(texto(meio, un.formatar_grandeza(b.forca, "forca"), vb.cor_forca(b.forca, cena.fmax)))
        if "tipo_nos" in self.camadas and self.classes_nos:
            from vtkmodules.vtkFiltersSources import vtkSphereSource
            grupos: dict[str, list] = {}           # rótulos sem sobreposição: os nós de um pilar num rótulo só
            for nid, xyz in cena.nos:
                info = self.classes_nos.get(nid)
                if info is None:
                    continue
                classe, taxa = info
                esf = vtkSphereSource()
                esf.SetCenter(*xyz)
                esf.SetRadius(0.022 * dim)
                esf.SetThetaResolution(20)
                esf.SetPhiResolution(14)
                saida.append(ator(esf, COR_NO.get(classe, (0.4, 0.4, 0.4))))
                chave = nid.split(".")[0] if "." in nid and not nid.startswith(("S.", "A.")) else nid
                grupos.setdefault(chave, []).append((xyz, classe, taxa))
            if "rotulos" in self.camadas and not self.rotulos_so_destaque:
                for chave, nos in grupos.items():
                    topo = max(q[0][2] for q in nos)
                    cx = sum(q[0][0] for q in nos) / len(nos)
                    cy = sum(q[0][1] for q in nos) / len(nos)
                    classes = "/".join(sorted({q[1] for q in nos}))
                    taxas = [q[2] for q in nos if q[2] is not None]
                    pior = max(taxas) if taxas else None
                    falha = pior is not None and pior > 1.0 + 1e-9
                    if len(nos) == 1 and not falha:
                        continue                   # nó de estaca que atende: só a cor da esfera (legenda)
                    rot = f"{chave} {classes}" + ("" if pior is None else f" {un.formatar_numero(pior, 2)}")
                    # nó do pilar: rótulo acima do topo do bloco; nó de baixo: abaixo do fundo, fora das barras
                    z = topo + 0.10 * dim if len(nos) > 1 or topo > 0.5 * dim else topo - 0.10 * dim
                    saida.append(texto((cx, cy, z), rot, COR_NO_FALHA if falha else (0.20, 0.20, 0.20), 11))
        if "triedro" in self.camadas:
            saida += self._triedro(cena, dim)
        if "setas" in self.camadas:
            for s in cena.setas:
                f = seta(s.p, s.v, 0.22 * dim)
                if f is not None:
                    saida.append(ator(f, COR_CARGA if s.tipo == "carga" else COR_REACAO))
                if "rotulos" in self.camadas:
                    n = math.sqrt(sum(c * c for c in s.v)) or 1.0
                    base = tuple(s.p[k] - s.v[k] / n * 0.26 * dim for k in range(3))
                    saida.append(texto(base, s.rotulo, (0.25, 0.25, 0.25), 12))
        return saida

    @staticmethod
    def _triedro(cena, dim: float) -> list:
        """Q.8b5: eixos x, y, z do bloco na origem do contrato (canto do contorno mais perto de (−x, −y), abaixo do
        fundo para não cobrir as estacas), vermelho, verde e azul, com o nome na ponta."""
        from vtkmodules.vtkRenderingAnnotation import vtkAxesActor
        from vtkmodules.vtkCommonTransforms import vtkTransform
        xs = [x for p in cena.prismas for x, _ in p.contorno]
        ys = [y for p in cena.prismas for _, y in p.contorno]
        eixos = vtkAxesActor()
        tr = vtkTransform()
        tr.Translate(min(xs) - 0.12 * dim, min(ys) - 0.12 * dim, 0.0)
        eixos.SetUserTransform(tr)
        L = 0.25 * dim
        eixos.SetTotalLength(L, L, L)
        eixos.SetShaftTypeToCylinder()
        eixos.SetCylinderRadius(0.03)
        eixos.SetConeRadius(0.25)
        eixos.SetXAxisLabelText("x")
        eixos.SetYAxisLabelText("y")
        eixos.SetZAxisLabelText("z")
        for cap in (eixos.GetXAxisCaptionActor2D(), eixos.GetYAxisCaptionActor2D(), eixos.GetZAxisCaptionActor2D()):
            tp = cap.GetCaptionTextProperty()
            tp.SetColor(0.15, 0.15, 0.15)
            tp.ShadowOff()
            tp.ItalicOff()
            tp.BoldOff()
            cap.GetTextActor().SetTextScaleModeToNone()
            tp.SetFontSize(14)
        return [eixos]

    # ------------------------------------------------------------------ câmera e quadro
    def vista_iso(self) -> None:
        cam = self.ren.GetActiveCamera()
        self.ren.ResetCamera()
        foco = cam.GetFocalPoint()
        d = cam.GetDistance()
        cam.SetViewUp(0, 0, 1)
        cam.SetPosition(foco[0] + 0.62 * d, foco[1] - 0.95 * d, foco[2] + 0.55 * d)
        self.ren.ResetCamera()
        cam.Zoom(1.15)

    def desenhar(self) -> None:
        if _ADIADAS is not None:                 # `desenho_adiado`: um quadro só, ao sair do bloco
            if not any(v is self for v in _ADIADAS):
                _ADIADAS.append(self)
            return
        # JA.16 (20/12/2026, notebook): escondida (o visualizador recém-criado no Calcular, antes de aparecer), a vista
        # não desenha: o 1º `paintEvent` do QVTKRenderWindowInteractor desenha a mesma cena. O Render() síncrono aqui
        # criava a janela do OpenGL e desenhava um quadro que ninguém via (~17 % da montagem do bloco no notebook)
        if self.interator is not None and not self.interator.isVisible():
            return
        self.janela.Render()

    def imagem(self, largura: int, altura: int) -> QImage:
        """O quadro do VTK como QImage (capturas, sem OpenGL na tela)."""
        from vtkmodules.util.numpy_support import vtk_to_numpy
        from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
        self.janela.SetSize(largura, altura)
        self.janela.Render()
        f = vtkWindowToImageFilter()
        f.SetInput(self.janela)
        f.ReadFrontBufferOff()
        f.Update()
        img = f.GetOutput()
        w, h, _ = img.GetDimensions()
        arr = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(h, w, -1)[::-1].copy()
        q = QImage(arr.data, w, h, w * arr.shape[2],
                   QImage.Format.Format_RGB888 if arr.shape[2] == 3 else QImage.Format.Format_RGBA8888)
        return q.copy()
