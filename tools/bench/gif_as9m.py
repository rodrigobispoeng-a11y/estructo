"""AS.9m: GIF da calha do beiral: a escolha na janela da macro, a volta no canto em 3D e o lado de fora inclinado.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/gif_as9m.py <arquivo.gif>"""
import copy
import math
import os
import sys

TAMANHO, ALVO = (960, 560), (-0.3, 0.6, 5.7)

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea

    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tools.bench.capturar_as9a import galpao
    app = QApplication([])
    aplicar_tema(app)
    letra, quadros, tempos = ImageFont.truetype("DejaVuSans.ttf", 20), [], []

    def quadro(imagem, texto, ms):
        folha = Image.new("RGB", (TAMANHO[0], TAMANHO[1] + 40), "white")
        imagem.thumbnail(TAMANHO)
        folha.paste(imagem, ((TAMANHO[0] - imagem.width) // 2, 0))
        ImageDraw.Draw(folha).text((14, TAMANHO[1] + 8), texto, fill="#202D29", font=letra)
        quadros.append(folha)
        tempos.append(ms)

    def com(calha):
        projeto, ed = galpao()
        telha = next(c for c in ed.conjuntos_metalicos if c.tipo == cj.COBRIR)
        telha.parametros["calha"] = calha
        return projeto, ed, telha

    projeto, _ed, telha = com(cj.SEM_CALHA)
    j = JanelaPrincipal()
    j.resize(1700, 1000)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.COBRIR)
    w.resize(1600, 930)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    for calha, texto in ((cj.SEM_CALHA, "A telha da cobertura parte sem calha"), (cj.RETANGULAR, "Escolha a calha: a vazão e o suporte saem pela conta")):
        telha.parametros = {**copy.deepcopy(telha.parametros), "calha": calha}
        w.abrir_macro(telha.id)
        for area in w.findChildren(QScrollArea):
            area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
        for _ in range(60):
            app.processEvents()
        q = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        quadro(Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1), texto, 2200)
    w.hide()
    j.hide()
    volta = [math.radians(225 + 45 * math.sin(2 * math.pi * k / 30)) for k in range(30)]
    for calha, angulos, texto, ms in ((cj.SEM_CALHA, volta[:1], "Beiral sem calha", 1500), (cj.RETANGULAR, volta, "Calha, suportes, pingadeira e condutor no pilar", 120),
                                      (cj.INCLINADA, volta[:1], "Lado de fora inclinado", 2000)):
        v = JanelaVista3D(com(calha)[1])
        v.resize(1100, 700)
        v.show()
        QTest.qWait(4000)
        v.vista.desenhar_agora()                             # o primeiro quadro enquadra o edifício
        cena = v.vista.renderer.ren
        camera = cena.GetActiveCamera()
        camera.ParallelProjectionOn()
        for a in angulos:
            camera.SetFocalPoint(*ALVO)
            camera.SetPosition(ALVO[0] + 20 * math.cos(a), ALVO[1] + 20 * math.sin(a), ALVO[2] - 4.0)
            camera.SetViewUp(0.0, 0.0, 1.0)
            camera.SetParallelScale(1.1)
            cena.ResetCameraClippingRange()
            v.vista.desenhar_agora()
            filtro = vtkWindowToImageFilter(input=cena.GetRenderWindow(), read_front_buffer=False)
            filtro.Update()
            saida = filtro.GetOutput()
            largura, altura, _n = saida.GetDimensions()
            pontos = vtk_to_numpy(saida.GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3]
            quadro(Image.fromarray(pontos.copy()), texto, ms)
        v.hide()
    paleta = [q.quantize(128) for q in quadros]
    paleta[0].save(sys.argv[1], save_all=True, append_images=paleta[1:], duration=tempos, loop=0)
    sys.stdout.flush()
    os._exit(0)
