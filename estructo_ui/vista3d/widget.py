"""Vista 3D do modelo no shell (I.3b, ADR-0005: VTK no Qt).

Barra própria: modo (pavimento isolado, vizinhos esmaecidos, edifício inteiro), vistas padrão (topo, frente, trás,
esquerda, direita, isométrica), perspectiva ou ortogonal e enquadrar. Navegação na área de desenho:
- botão esquerdo arrastado ou Shift + botão do meio: órbita em torno do alvo;
- botão do meio ou direito arrastado: pan;
- roda: zoom no ponto sob o cursor (o ponto fica parado na tela);
- cubo de orientação no canto (clique num eixo gira a vista para ele).

Sem OpenGL na tela (plataforma "offscreen" do Qt nos testes) o VTK desenha fora da tela e a área mostra só um aviso;
a cena, os modos e a câmera continuam funcionando.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QComboBox, QLabel, QToolBar, QToolButton, QVBoxLayout, QWidget

from estructo.cena3d import MODOS, Cena3D
from estructo_ui.tema import CORES
from estructo_ui.vista3d.renderer_vtk import RendererVTK

ROTULOS_VISTAS = (("topo", "Topo"), ("frente", "Frente"), ("tras", "Trás"), ("esquerda", "Esquerda"),
                  ("direita", "Direita"), ("iso", "Isométrica"))
FATOR_ZOOM = 1.15                     # por clique da roda


def _rgb(hexa: str) -> tuple[float, float, float]:
    hexa = hexa.lstrip("#")
    return tuple(int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4))


def tela_tem_opengl() -> bool:
    return QGuiApplication.platformName() not in ("offscreen", "minimal", "")


def zoom_no_ponto(camera, ponto, fator: float) -> None:
    """Aproxima (fator > 1) ou afasta a câmera mantendo `ponto` (no plano focal, sob o cursor) parado na tela:
    posição e alvo andam para o ponto na razão 1/fator; na ortogonal, a escala também divide por fator."""
    f = 1.0 / fator
    pos, alvo = camera.GetPosition(), camera.GetFocalPoint()
    camera.SetPosition(*(ponto[i] + (pos[i] - ponto[i]) * f for i in range(3)))
    camera.SetFocalPoint(*(ponto[i] + (alvo[i] - ponto[i]) * f for i in range(3)))
    if camera.GetParallelProjection():
        camera.SetParallelScale(camera.GetParallelScale() * f)
        # na ortogonal a distância não muda o tamanho: volta a câmera para a distância de antes
        d = [pos[i] - alvo[i] for i in range(3)]
        novo_alvo = camera.GetFocalPoint()
        camera.SetPosition(*(novo_alvo[i] + d[i] for i in range(3)))


class Vista3D(QWidget):
    """Mostra um edifício na `Cena3D` com o `RendererVTK`."""
    cameraMudou = Signal()

    def __init__(self, parent: QWidget | None = None, fundo_escuro: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("vista3d")
        self.na_tela = tela_tem_opengl()
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(0)
        self.barra = QToolBar()
        self.barra.setObjectName("barraVista3d")
        self.modo = QComboBox()
        self.modo.setObjectName("modoVista3d")
        for chave, rotulo in MODOS.items():
            self.modo.addItem(rotulo, chave)
        self.modo.setCurrentIndex(list(MODOS).index("edificio"))
        self.modo.currentIndexChanged.connect(lambda _i: self.definir_modo(self.modo.currentData()))
        self.barra.addWidget(self.modo)
        self.barra.addSeparator()
        self.botoes: dict[str, QToolButton] = {}
        for chave, rotulo in ROTULOS_VISTAS:
            b = QToolButton()
            b.setText(rotulo)
            b.setObjectName(f"vista3d_{chave}")
            b.clicked.connect(lambda _c=False, k=chave: self.vista_padrao(k))
            self.barra.addWidget(b)
            self.botoes[chave] = b
        self.barra.addSeparator()
        self.ortogonal = QToolButton()
        self.ortogonal.setText("Ortogonal")
        self.ortogonal.setObjectName("vista3d_ortogonal")
        self.ortogonal.setCheckable(True)
        self.ortogonal.toggled.connect(self.definir_ortogonal)
        self.barra.addWidget(self.ortogonal)
        enquadrar = QToolButton()
        enquadrar.setText("Enquadrar")
        enquadrar.setObjectName("vista3d_enquadrar")
        enquadrar.clicked.connect(lambda: self.enquadrar())
        self.barra.addWidget(enquadrar)
        coluna.addWidget(self.barra)

        self.interator = None
        self.fechada = False
        if self.na_tela:
            import vtkmodules.qt
            vtkmodules.qt.PyQtImpl = "PySide6"
            from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
            self.interator = QVTKRenderWindowInteractor(self)
            janela = self.interator.GetRenderWindow()
            janela.SetMultiSamples(8)
            coluna.addWidget(self.interator, 1)
        else:
            from vtkmodules.vtkRenderingCore import vtkRenderWindow
            janela = vtkRenderWindow()
            janela.SetOffScreenRendering(1)
            janela.SetSize(320, 240)
            aviso = QLabel("Vista 3D sem OpenGL nesta tela (desenho fora da tela)")
            aviso.setObjectName("avisoSemOpenGL")
            aviso.setAlignment(Qt.AlignmentFlag.AlignCenter)
            coluna.addWidget(aviso, 1)
        self.janela = janela
        self.renderer = RendererVTK(janela, ssao=self.na_tela)
        self.cena = Cena3D(self.renderer)
        self.definir_fundo_escuro(fundo_escuro)
        self.cubo = None
        if self.interator is not None:
            self._configurar_interacao()
            self.interator.Initialize()

    # --- interação -----------------------------------------------------------------------------
    def _configurar_interacao(self) -> None:
        from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
        from vtkmodules.vtkInteractionWidgets import vtkCameraOrientationWidget
        estilo = vtkInteractorStyleTrackballCamera()
        estilo.SetDefaultRenderer(self.renderer.ren)
        interator = self.interator

        def roda(fator):
            def tratar(_obj, _evento):
                x, y = interator.GetEventPosition()
                self._zoom_no_cursor(x, y, fator)
            return tratar
        estilo.AddObserver("MouseWheelForwardEvent", roda(FATOR_ZOOM))
        estilo.AddObserver("MouseWheelBackwardEvent", roda(1 / FATOR_ZOOM))

        def meio_aperta(_obj, _evento):
            if interator.GetShiftKey():
                estilo.StartRotate()
            else:
                estilo.StartPan()

        def meio_solta(_obj, _evento):
            estilo.EndRotate() if estilo.GetState() == 1 else estilo.EndPan()
            self._camera_mudou()

        estilo.AddObserver("MiddleButtonPressEvent", meio_aperta)
        estilo.AddObserver("MiddleButtonReleaseEvent", meio_solta)
        estilo.AddObserver("RightButtonPressEvent", lambda _o, _e: estilo.StartPan())
        estilo.AddObserver("RightButtonReleaseEvent", lambda _o, _e: (estilo.EndPan(), self._camera_mudou()))
        estilo.AddObserver("LeftButtonReleaseEvent", lambda _o, _e: (estilo.OnLeftButtonUp(), self._camera_mudou()))
        interator.SetInteractorStyle(estilo)
        self.estilo = estilo
        cubo = vtkCameraOrientationWidget()
        cubo.SetParentRenderer(self.renderer.ren)
        cubo.SetInteractor(interator)
        cubo.On()
        self.cubo = cubo

    def _zoom_no_cursor(self, x: int, y: int, fator: float) -> None:
        ren = self.renderer.ren
        cam = ren.GetActiveCamera()
        # ponto sob o cursor na profundidade do plano focal
        ren.SetWorldPoint(*cam.GetFocalPoint(), 1.0)
        ren.WorldToDisplay()
        z = ren.GetDisplayPoint()[2]
        ren.SetDisplayPoint(x, y, z)
        ren.DisplayToWorld()
        w = ren.GetWorldPoint()
        ponto = (w[0] / w[3], w[1] / w[3], w[2] / w[3]) if w[3] else cam.GetFocalPoint()
        zoom_no_ponto(cam, ponto, fator)
        self._camera_mudou()
        self.desenhar()

    def _camera_mudou(self) -> None:
        self.cena.camera = self.renderer.camera()
        self.cameraMudou.emit()

    # --- conteúdo ------------------------------------------------------------------------------
    def carregar(self, edificio, pavimento_id: str | None = None, modo: str | None = None,
                 enquadrar: bool = True) -> None:
        """Mostra o edifício (abrir projeto, trocar de edifício, mudar plantas ou cotas)."""
        self.cena.carregar(edificio)
        if modo is not None:
            self.modo.blockSignals(True)
            self.modo.setCurrentIndex(list(MODOS).index(modo))
            self.modo.blockSignals(False)
        self.cena.definir_modo(self.modo.currentData(), pavimento_id)
        if enquadrar:
            self.cena.vista_padrao("iso")
        self.desenhar()

    def aplicar(self, diferenca) -> set[str]:
        """Diferença do domínio (comando, desfazer, refazer): refaz só os elementos afetados."""
        if self.cena.edificio is None or (diferenca.edificio_id and diferenca.edificio_id != self.cena.edificio.id):
            return set()
        afetados = self.cena.aplicar(diferenca)
        self.desenhar()
        return afetados

    def definir_pavimento(self, pavimento_id: str | None) -> None:
        self.cena.definir_modo(self.cena.modo, pavimento_id)
        self.desenhar()

    def definir_modo(self, modo: str) -> None:
        self.cena.camera = self.renderer.camera()
        self.cena.definir_modo(modo, self.cena.pavimento_ativo)     # a câmera fica onde está
        self.desenhar()

    def vista_padrao(self, nome: str) -> None:
        self.cena.camera = self.renderer.camera()
        cam = self.cena.vista_padrao(nome)
        self.ortogonal.blockSignals(True)
        self.ortogonal.setChecked(cam.ortogonal)
        self.ortogonal.blockSignals(False)
        self.desenhar()

    def definir_ortogonal(self, ortogonal: bool) -> None:
        from dataclasses import replace
        self.cena.camera = replace(self.renderer.camera(), ortogonal=ortogonal)
        self.cena.enquadrar()
        self.desenhar()

    def enquadrar(self, ids=None) -> None:
        self.cena.camera = self.renderer.camera()
        self.cena.enquadrar(ids)
        self.desenhar()

    def definir_fundo_escuro(self, escuro: bool) -> None:
        self.renderer.ren.SetBackground(*_rgb(CORES.fundo_vista_escuro if escuro else CORES.fundo_vista))
        self.desenhar()

    def desenhar(self) -> None:
        if not self.fechada:
            self.renderer.desenhar()

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.fechar()
        super().closeEvent(evento)

    def fechar(self) -> None:
        """Libera a janela VTK (contexto OpenGL). Chamar antes de destruir o widget; chamar de novo não faz nada."""
        if self.fechada:
            return
        self.fechada = True
        if self.cubo is not None:
            self.cubo.Off()
            self.cubo = None
        if self.interator is not None:
            self.interator.Finalize()
        else:
            self.janela.Finalize()
