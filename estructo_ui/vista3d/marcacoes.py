"""Marcações por cima da vista 3D (thread «Visualizador 3D», pedido do Eng. Rodrigo de 27/11/2026, como as do Trimble
Connect): nuvem de revisão, seta, linha, texto com chamada e desenho livre, em magenta.

As marcações guardam pontos 3D (presos ao modelo: na face sob o cursor ou, no vazio, no plano do foco da câmera) e são
redesenhadas na tela a cada quadro, então acompanham a órbita, o zoom e o panorama. O traçado na tela (arcos da nuvem,
ponta da seta, chamada) vem de `estructo.desenho.marcacao_tela`.
"""
from __future__ import annotations

import math

from estructo.desenho import marcacao_tela as mt
from estructo.modelo.anotacoes import COR_MARCACAO, Marcacao
from estructo_ui.observadores_vtk import fraco

LARGURA_MARCACAO = 2.0
TAMANHO_TEXTO_MARCACAO = 18
FOLGA_SUBLINHADO_PX = 3.0
# seleção (04/12/2026): halo na cor do contorno da seleção do 3D (renderer_vtk.COR_SELECAO_CONTORNO) por baixo da
# marcação e grips quadrados do lado do grip da planta (desenho2d/grips.GRIP_PX)
LARGURA_HALO = 5.0
LADO_GRIP_PX = 10.0
COR_BORDA_GRIP = "#202D29"       # lateral escura do tema: o grip se destaca do halo e do concreto
LIMITE_HISTORICO = 50


def cor_rgb(cor: str) -> tuple[float, float, float]:
    return tuple(int(cor[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


class CamadaMarcacoes:
    """As marcações de uma vista (e a prévia da que está sendo desenhada), como atores 2D no renderer do VTK."""

    def __init__(self, renderer) -> None:
        self.renderer = renderer
        self.marcacoes: list[Marcacao] = []
        self.previa: Marcacao | None = None
        self.selecionada: Marcacao | None = None     # 04/12/2026: a marcação escolhida (Delete apaga, arrasto move)
        self.historico: list[list[Marcacao]] = []    # cópias antes de cada mudança: o Ctrl+Z / Desfazer volta uma
        self._atores: list = []
        self._observador = renderer.ren.AddObserver("StartEvent", fraco(self.atualizar, com_args=False))

    # --- pontos -----------------------------------------------------------------------------------------------------
    def ponto_3d(self, x: float, y: float) -> tuple[float, float, float]:
        """O ponto 3D do pixel: na face do modelo sob o cursor; no vazio, no plano do foco da câmera (de frente)."""
        achado = self.renderer.ponto_na_superficie(int(round(x)), int(round(y)))
        if achado is not None:
            return tuple(float(c) for c in achado[0])
        ren = self.renderer.ren
        cam = ren.GetActiveCamera()
        ren.SetWorldPoint(*cam.GetFocalPoint(), 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(float(x), float(y), z)
        ren.DisplayToWorld()
        wx, wy, wz, w = ren.GetWorldPoint()
        return (wx / w, wy / w, wz / w) if w else tuple(cam.GetFocalPoint())

    def na_tela(self, p) -> tuple[float, float]:
        return self.renderer.ponto_na_tela(p)

    # --- desenho ----------------------------------------------------------------------------------------------------
    def limpar(self) -> None:
        """Tira todas as marcações e o histórico (a captura levou as marcações para a anotação)."""
        self.marcacoes = []
        self.previa = None
        self.selecionada = None
        self.historico = []
        self.atualizar()

    def carregar(self, marcacoes) -> None:
        """Marcações de uma vista salva: entram no lugar das da vista, sem seleção nem histórico."""
        self.marcacoes = list(marcacoes)
        self.previa = None
        self.selecionada = None
        self.historico = []

    # --- histórico (Ctrl+Z) -----------------------------------------------------------------------------------------
    def registrar(self) -> None:
        """Guarda o estado antes de uma mudança (nova, apagada, movida, todas apagadas)."""
        import copy
        self.historico.append(copy.deepcopy(self.marcacoes))
        del self.historico[:-LIMITE_HISTORICO]

    def desfazer(self) -> bool:
        if not self.historico:
            return False
        id_sel = self.selecionada.id if self.selecionada is not None else None
        self.marcacoes = self.historico.pop()
        self.selecionada = next((m for m in self.marcacoes if m.id == id_sel), None)
        return True

    # --- seleção e edição (pedido de 04/12/2026) -------------------------------------------------------------------
    def marcacao_no_pixel(self, x: float, y: float) -> Marcacao | None:
        """A marcação cuja linha passa a até FOLGA_TRACO_PX do pixel (a nuvem também pelo retângulo dela, o texto pelo
        retângulo das letras); a mais perto, e no empate a de cima (a mais nova)."""
        melhor, achada = math.inf, None
        for m in reversed(self.marcacoes):
            tracos = self.tracos(m)
            if m.tipo == "Nuvem" and len(m.pontos) == 2:     # os arcos tocam o retângulo só nas pontas: ele conta
                (ax, ay), (bx, by) = (self.na_tela(p) for p in m.pontos)
                tracos = [*tracos, [(ax, ay), (bx, ay), (bx, by), (ax, by), (ax, ay)]]
            d = mt.distancia_tracos((x, y), tracos)
            caixa = self._caixa_texto(m)
            if caixa is not None and caixa[0] <= x <= caixa[2] and caixa[1] <= y <= caixa[3]:
                d = 0.0
            if d <= mt.FOLGA_TRACO_PX and d < melhor:
                melhor, achada = d, m
        return achada

    def _caixa_texto(self, m: Marcacao):
        if m.tipo != "Texto" or len(m.pontos) != 2 or not m.texto:
            return None
        a, t = (self.na_tela(p) for p in m.pontos)
        largura = self._largura_texto(m.texto)
        _linha, canto, _al = mt.chamada_texto(a, t, largura)
        return canto[0], canto[1], canto[0] + largura, canto[1] + TAMANHO_TEXTO_MARCACAO + 2 * FOLGA_SUBLINHADO_PX

    def grips(self, m: Marcacao | None = None):
        m = m or self.selecionada
        return mt.grips(m.tipo, [self.na_tela(p) for p in m.pontos]) if m is not None else []

    def profundidades(self, m: Marcacao) -> list[float]:
        """O z de tela (0 a 1) de cada ponto: o arrasto anda no plano da tela que passa pelo ponto."""
        ren = self.renderer.ren
        zs = []
        for p in m.pontos:
            ren.SetWorldPoint(*p, 1.0)
            ren.WorldToDisplay()
            zs.append(ren.GetDisplayPoint()[2])
        return zs

    def do_pixel_na_profundidade(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        ren = self.renderer.ren
        ren.SetDisplayPoint(float(x), float(y), float(z))
        ren.DisplayToWorld()
        wx, wy, wz, w = ren.GetWorldPoint()
        return (wx / w, wy / w, wz / w) if w else (wx, wy, wz)

    def remover(self) -> None:
        for ator in self._atores:
            self.renderer.ren.RemoveActor2D(ator)
        self._atores = []
        if self._observador is not None:
            self.renderer.ren.RemoveObserver(self._observador)
            self._observador = None

    def tracos(self, m: Marcacao) -> list[list[tuple[float, float]]]:
        """As polilinhas da marcação na tela (px)."""
        tela = [self.na_tela(p) for p in m.pontos]
        if m.tipo == "Nuvem" and len(tela) == 2:
            pts = mt.nuvem(*tela)
            return [pts] if pts else [[tela[0], (tela[1][0], tela[0][1]), tela[1], (tela[0][0], tela[1][1]),
                                       tela[0]]]
        if m.tipo == "Seta" and len(tela) == 2:
            a, b = mt.ponta_seta(*tela)
            return [tela, [a, tela[1], b]]
        if m.tipo == "Texto" and len(tela) == 2:
            linha, _canto, _al = mt.chamada_texto(tela[0], tela[1], self._largura_texto(m.texto))
            return [linha]
        return [tela] if len(tela) >= 2 else []

    def _grip(self, x: float, y: float) -> list:
        """Um grip: quadrado cheio na cor da seleção com borda escura, de LADO_GRIP_PX na tela (por cima das linhas).
        A borda é um quadrado escuro 2 px maior por baixo (os atores 2D saem na ordem em que entram)."""
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D
        atores = []
        for cor, r in ((COR_BORDA_GRIP, LADO_GRIP_PX / 2 + 1.5), (COR_SELECAO, LADO_GRIP_PX / 2)):
            pts, quad = vtkPoints(), vtkCellArray()
            quad.InsertNextCell(4)
            for cx, cy in ((x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)):
                quad.InsertCellPoint(pts.InsertNextPoint(cx, cy, 0.0))
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetPolys(quad)
            mapper = vtkPolyDataMapper2D()
            mapper.SetInputData(poly)
            ator = vtkActor2D()
            ator.SetMapper(mapper)
            ator.GetProperty().SetColor(*cor_rgb(cor))
            self.renderer.ren.AddActor2D(ator)
            atores.append(ator)
        return atores

    def _largura_texto(self, texto: str) -> float:
        from vtkmodules.vtkRenderingCore import vtkTextActor
        ator = vtkTextActor()
        ator.SetInput(texto or " ")
        self._estilo_texto(ator, COR_MARCACAO)
        caixa = [0.0] * 4
        ator.GetBoundingBox(self.renderer.ren, caixa)
        return max(0.0, caixa[1] - caixa[0]) + 2 * FOLGA_SUBLINHADO_PX

    @staticmethod
    def _estilo_texto(ator, cor: str) -> None:
        tp = ator.GetTextProperty()
        tp.SetFontSize(TAMANHO_TEXTO_MARCACAO)
        tp.SetFontFamilyToArial()
        tp.SetColor(*cor_rgb(cor))
        tp.SetJustificationToLeft()
        tp.SetVerticalJustificationToBottom()

    def atualizar(self) -> None:
        """Refaz os atores 2D com a câmera atual (chamado no começo de cada quadro)."""
        from vtkmodules.vtkCommonCore import vtkPoints
        from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
        from vtkmodules.vtkRenderingCore import vtkActor2D, vtkPolyDataMapper2D, vtkTextActor
        ren = self.renderer.ren
        for ator in self._atores:
            ren.RemoveActor2D(ator)
        self._atores = []
        todas = [*self.marcacoes, *([self.previa] if self.previa is not None else [])]
        if self.selecionada is not None and self.selecionada not in self.marcacoes:
            self.selecionada = None
        camadas: list[tuple[str, list, float]] = []
        if self.selecionada is not None:                 # halo da seleção por baixo, na cor da seleção do 3D
            halo = list(self.tracos(self.selecionada))
            caixa = self._caixa_texto(self.selecionada)
            if caixa is not None:
                x0, y0, x1, y1 = caixa
                halo.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])
            camadas.append((COR_SELECAO, halo, LARGURA_HALO))
        por_cor: dict[str, list] = {}
        for m in todas:
            por_cor.setdefault(m.cor, []).extend(self.tracos(m))
        camadas += [(cor, tracos, LARGURA_MARCACAO) for cor, tracos in por_cor.items()]
        for cor, tracos, largura in camadas:
            if not tracos:
                continue
            pts, linhas = vtkPoints(), vtkCellArray()
            for traco in tracos:
                linhas.InsertNextCell(len(traco))
                for x, y in traco:
                    linhas.InsertCellPoint(pts.InsertNextPoint(x, y, 0.0))
            poly = vtkPolyData()
            poly.SetPoints(pts)
            poly.SetLines(linhas)
            mapper = vtkPolyDataMapper2D()
            mapper.SetInputData(poly)
            ator = vtkActor2D()
            ator.SetMapper(mapper)
            pr = ator.GetProperty()
            pr.SetColor(*cor_rgb(cor))
            pr.SetLineWidth(largura)
            ren.AddActor2D(ator)
            self._atores.append(ator)
        for (gx, gy), _alvos in self.grips():
            self._atores.extend(self._grip(gx, gy))
        for m in todas:
            if m.tipo != "Texto" or len(m.pontos) != 2 or not m.texto:
                continue
            a, t = (self.na_tela(p) for p in m.pontos)
            _linha, canto, _al = mt.chamada_texto(a, t, self._largura_texto(m.texto))
            rotulo = vtkTextActor()
            rotulo.SetInput(m.texto)
            self._estilo_texto(rotulo, m.cor)
            rotulo.SetPosition(canto[0] + FOLGA_SUBLINHADO_PX, canto[1] + FOLGA_SUBLINHADO_PX)
            ren.AddActor2D(rotulo)
            self._atores.append(rotulo)


COR_SELECAO = "#FDCB14"      # = renderer_vtk.COR_SELECAO_CONTORNO (0.992, 0.796, 0.078)


def imagem_da_vista(renderer):
    """A vista como está na tela (modelo e marcações), em QImage RGB, para a captura da anotação."""
    import numpy as np
    from PySide6.QtGui import QImage
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    janela = renderer.janela
    if hasattr(renderer, "colher_malhas"):
        renderer.colher_malhas(esperar=True)       # malhas montadas noutra linha entram antes da imagem
    janela.Render()
    filtro = vtkWindowToImageFilter()
    filtro.SetInput(janela)
    filtro.SetInputBufferTypeToRGB()
    filtro.ReadFrontBufferOff()
    filtro.Update()
    img = filtro.GetOutput()
    largura, altura, _ = img.GetDimensions()
    arr = np.ascontiguousarray(vtk_to_numpy(img.GetPointData().GetScalars()).reshape(altura, largura, 3)[::-1])
    return QImage(arr.data, largura, altura, 3 * largura, QImage.Format.Format_RGB888).copy()


def camera_da_vista(renderer) -> dict:
    """A câmera da vista para guardar na anotação (graus no campo de visão)."""
    c = renderer.ren.GetActiveCamera()
    return {"foco": tuple(float(v) for v in c.GetFocalPoint()), "posicao": tuple(float(v) for v in c.GetPosition()),
            "cima": tuple(float(v) for v in c.GetViewUp()), "ortogonal": bool(c.GetParallelProjection()),
            "campo": float(c.GetViewAngle()), "escala": float(2 * c.GetParallelScale())}


# --- edição do texto no lugar (pedido do Eng. Rodrigo de 05/12/2026: duplo clique na marcação Texto) -----------------
MARGEM_EDITOR_PX = 6         # folga à direita da caixa de edição, para o cursor no fim do texto


def editor_texto(pai):
    """A caixa que edita o texto de uma marcação Texto por cima das letras: Enter (ou perder o foco) confirma, Esc
    cancela. Janela nativa própria, como a barra flutuante: fica por cima da área do VTK (também nativa, OpenGL)."""
    from PySide6.QtCore import QEvent, Qt, Signal
    from PySide6.QtGui import QKeySequence
    from PySide6.QtWidgets import QLineEdit

    class EditorTextoMarcacao(QLineEdit):
        cancelado = Signal()
        esc_proprio = True       # o filtro do Esc da janela principal (`teclas_globais`) deixa a tecla chegar aqui

        def event(self, evento):
            # digitando, toda tecla sem Ctrl/Alt é da caixa: o Esc cancela (não conclui a Marcação pelo atalho da
            # janela nem solta a escolha pelo da vista), Enter confirma (não conclui um comando) e letras soltas não
            # disparam atalhos de uma tecla; Delete, Ctrl+Z, Ctrl+C/V o QLineEdit já pega para si
            livres = Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.KeypadModifier
            if (evento.type() == QEvent.Type.ShortcutOverride
                    and not (evento.modifiers() & ~livres)):
                evento.accept()
                return True
            return super().event(evento)

        def keyPressEvent(self, evento):
            if evento.key() == Qt.Key.Key_Escape:
                self.cancelado.emit()
                return
            super().keyPressEvent(evento)

    ed = EditorTextoMarcacao(pai)
    ed.setObjectName("tc_editor_texto_marcacao")
    ed.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
    ed.setFrame(False)
    ed.setToolTip("Enter confirma; Esc cancela (" + QKeySequence(QKeySequence.StandardKey.Undo).toString() +
                  " depois volta o texto anterior)")
    ed.hide()
    return ed


def preparar_editor(ed, m: Marcacao, caixa, escala: float) -> None:
    """Fonte, cores e tamanho da caixa para a marcação `m`: a mesma letra da marcação (Arial, TAMANHO_TEXTO_MARCACAO px
    do VTK) na cor dela, sobre fundo branco com contorno da cor da seleção. `caixa` é o retângulo das letras em pixels
    do VTK (x0, y0, x1, y1, origem embaixo); a posição na tela fica com quem chama."""
    # a fonte vai na folha de estilo (a do tema põe tamanho em todo QLineEdit e passaria por cima de um setFont)
    px = max(8, round(TAMANHO_TEXTO_MARCACAO / escala))
    # cor da marcação e da seleção (não são do tema: não mudam com claro/escuro, como as próprias marcações)
    ed.setStyleSheet(f"QLineEdit#tc_editor_texto_marcacao {{ background: #FFFFFF; color: {m.cor}; "
                     f"font-family: Arial; font-size: {px}px; border: 2px solid {COR_SELECAO}; "
                     f"padding: 0 {FOLGA_SUBLINHADO_PX - 2:.0f}px; }}")
    ed.ensurePolished()
    ed.setText(m.texto)
    ed.selectAll()
    ed._largura_minima = 0.0
    ajustar_largura(ed, (caixa[2] - caixa[0]) / escala + 4)     # cobre as letras e o halo da escolha


def ajustar_largura(ed, minima: float = 0.0) -> None:
    """A caixa cresce com o texto (nunca menor que as letras da marcação)."""
    largura = ed.fontMetrics().horizontalAdvance(ed.text() or " ") + 2 * FOLGA_SUBLINHADO_PX + 4 + MARGEM_EDITOR_PX
    minima = max(minima, getattr(ed, "_largura_minima", 0.0))
    ed._largura_minima = minima
    ed.resize(round(max(largura, minima)), ed.fontMetrics().height() + 8)
