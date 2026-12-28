"""AS.9d: a abertura na cobertura e a telha translúcida: a folha em PDF, as janelas, o 3D e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9d.py <pasta de saída>"""
import math
import os
import sys

TAMANHO, ALVO = (960, 560), (6.0, 7.5, 6.0)
CANTOS = ((2.0, 6.5, 6.0), (4.0, 8.5, 6.0))

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tests.test_macros_metalicas_met20d import _por
    from tests.test_macros_metalicas_met20e import _de_aco_cheio
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    letra, quadros, tempos = ImageFont.truetype("DejaVuSans.ttf", 20), [], []

    def quadro(imagem, texto, ms):
        folha = Image.new("RGB", (TAMANHO[0], TAMANHO[1] + 40), "white")
        imagem = imagem.copy()
        imagem.thumbnail(TAMANHO)
        folha.paste(imagem, ((TAMANHO[0] - imagem.width) // 2, 0))
        ImageDraw.Draw(folha).text((14, TAMANHO[1] + 8), texto, fill="#202D29", font=letra)
        quadros.append(folha)
        tempos.append(ms)

    def da_janela(w, texto, ms, nome=""):
        for _ in range(40):
            app.processEvents()
        q = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        imagem = Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1)
        quadro(imagem, texto, ms)
        if nome:
            imagem.save(os.path.join(saida, f"{nome}.png"))

    projeto, ed, _base, tercas = _de_aco_cheio()
    telha = _por(ed, cj.COBRIR, base=list(tercas.barras.values())[:1])
    j = JanelaPrincipal()
    j.resize(1700, 1000)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.ABRIR)
    w.resize(1600, 930)
    w.show()
    w.raise_()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.caixa_fora.setChecked(True)
    da_janela(w, "Aço › Abertura na cobertura: marque dois cantos do vão em planta", 1800)
    w.quadro.marcar(CANTOS[0])
    for k in range(1, 9):
        onde = [a + (b - a) * k / 8 for a, b in zip(*CANTOS)]
        w.quadro._cursor = w.vista.no_plano(onde)[:2]  # noqa: SLF001
        w.quadro.update()
        da_janela(w, "Aço › Abertura na cobertura: marque dois cantos do vão em planta", 90)
    w.quadro.marcar(CANTOS[1])
    da_janela(w, "A terça é cortada e entram as travessas e os barrotes", 2400, "AS.9d-macro-abertura")
    w.hide()
    w = j.abrir_macro_metalica(cj.COBRIR)
    w.resize(1600, 930)
    w.show()
    w.raise_()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.caixa_fora.setChecked(True)
    w.abrir_macro(telha.id)
    w.painel.campos["translucida"].setCurrentText(cj.COM_TRANSLUCIDA)
    w.aplicar_macro()
    for area in w.findChildren(QScrollArea):
        area.ensureWidgetVisible(w.painel.campos["translucida_e"])
    da_janela(w, "Telha da cobertura: translúcida em faixas, uma a cada tantas telhas", 2600, "AS.9d-macro-telha")
    w.hide()
    j.hide()

    telha = next(c for c in ed.conjuntos_metalicos if c.id == telha.id)
    escolha = md.Escolha(desenhos=frozenset(f"{n} - {telha.nome}" for n in ("Planta de telhamento", "Detalhes do telhamento")))
    for d in md.documentos(ed, projeto.criterios, escolha)[0]:
        saida_folha.exportar_pdf_documento(d, os.path.join(saida, f"AS.9d-{d.nome.replace(' ', '-')}.pdf"))

    v = JanelaVista3D(ed)
    v.resize(1500, 900)
    v.show()
    QTest.qWait(4000)
    v.vista.desenhar_agora()                                 # o primeiro quadro enquadra o edifício
    cena = v.vista.renderer.ren
    camera = cena.GetActiveCamera()
    for k in range(36):
        volta = math.radians(200 + 35 * math.sin(2 * math.pi * k / 36))
        camera.SetFocalPoint(*ALVO)
        camera.SetPosition(ALVO[0] + 17 * math.cos(volta), ALVO[1] + 17 * math.sin(volta), ALVO[2] + 11.0)
        camera.SetViewUp(0.0, 0.0, 1.0)
        v.vista.desenhar_agora()
        cena.ResetCameraClippingRange()
        cena.GetRenderWindow().Render()
        filtro = vtkWindowToImageFilter(input=cena.GetRenderWindow(), read_front_buffer=False)
        filtro.Update()
        largura, altura, _n = filtro.GetOutput().GetDimensions()
        pontos = vtk_to_numpy(filtro.GetOutput().GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3]
        imagem = Image.fromarray(pontos.copy())
        quadro(imagem, "No 3D: o vão com a gola e as faixas translúcidas", 110)
        if k == 0:
            imagem.save(os.path.join(saida, "AS.9d-3d.png"))
    paleta = [q.quantize(128) for q in quadros]
    paleta[0].save(os.path.join(saida, "AS.9d-uso.gif"), save_all=True, append_images=paleta[1:], duration=tempos, loop=0)
    sys.stdout.flush()
    os._exit(0)
