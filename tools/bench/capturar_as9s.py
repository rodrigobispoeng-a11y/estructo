"""AS.9s: os vãos no steel deck e nos painéis: as folhas em PDF, a janela, o 3D e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9s.py <pasta de saída>"""
import math
import os
import sys

TAMANHO, ALVO = (960, 560), (5.5, 2.5, 6.0)
VAOS = ((((3.8, 1.2, 6.0), (5.2, 3.4, 6.0)), "2,20 m de través: requadro de aço até as vigas", "AS.9s-macro-requadro"),
        (((7.0, 1.8, 6.0), (8.0, 2.4, 6.0)), "60 cm: barras em volta, sem requadro", "AS.9s-macro-armadura"),
        (((10.3, 3.0, 6.0), (10.6, 3.2, 6.0)), "20 cm: o vão pequeno não pede reforço", ""))


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import produtos_fechamento as pr
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tests.test_aberturas_piso_as9s import _cantos, _piso
    from tools.bench.capturar_as9g import piso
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

    projeto, ed = piso()
    j = JanelaPrincipal()
    j.resize(1700, 1000)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.VAZAR)
    w.resize(1600, 930)
    w.show()
    w.raise_()
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.caixa_fora.setChecked(True)
    marque = "Aço › Vão no piso: marque dois cantos do vão em planta"
    da_janela(w, marque, 1600)
    for cantos, texto, nome in VAOS:
        j.abrir_macro_metalica(cj.VAZAR)                     # lançado um, a ferramenta volta a selecionar
        w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
        w.quadro.marcar(cantos[0])
        for k in range(1, 7):
            onde = [a + (b - a) * k / 6 for a, b in zip(*cantos)]
            w.quadro._cursor = w.vista.no_plano(onde)[:2]  # noqa: SLF001
            w.quadro.update()
            da_janela(w, marque, 90)
        w.quadro.marcar(cantos[1])
        da_janela(w, texto, 2400, nome)
    w.hide()
    j.hide()

    area = next(c for c in ed.conjuntos_metalicos if c.tipo == cj.AREA)
    for d in md.documentos(ed, projeto.criterios)[0]:
        if d.nome == f"Laje de steel deck - {area.nome}":
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, "AS.9s-laje.pdf"))
    q, e, _c, _v = _piso(_cantos(0.8, 2.2, 1.2, 3.4), _cantos(7.7, 8.5, 1.5, 1.7), vigas=[1.25 * k for k in range(1, 10) if k != 1],
                         area={"linha": pr.WALL, "produto": "Painel Wall 1,20 × 2,50 m", "espessura": "55 mm"})
    for d in md.documentos(e, q.criterios)[0]:
        if d.nome.startswith("Paginação"):
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, "AS.9s-paineis.pdf"))

    v = JanelaVista3D(ed)
    v.resize(1500, 900)
    v.show()
    QTest.qWait(4000)
    v.vista.desenhar_agora()                                 # o primeiro quadro enquadra o edifício
    cena = v.vista.renderer.ren
    camera = cena.GetActiveCamera()
    for k in range(36):
        volta = math.radians(250 + 35 * math.sin(2 * math.pi * k / 36))
        camera.SetFocalPoint(*ALVO)
        camera.SetPosition(ALVO[0] + 9 * math.cos(volta), ALVO[1] + 9 * math.sin(volta), ALVO[2] + 7.0)
        camera.SetViewUp(0.0, 0.0, 1.0)
        v.vista.desenhar_agora()
        cena.ResetCameraClippingRange()
        cena.GetRenderWindow().Render()
        filtro = vtkWindowToImageFilter(input=cena.GetRenderWindow(), read_front_buffer=False)
        filtro.Update()
        largura, altura, _n = filtro.GetOutput().GetDimensions()
        pontos = vtk_to_numpy(filtro.GetOutput().GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3]
        imagem = Image.fromarray(pontos.copy())
        quadro(imagem, "No 3D: os vãos no concreto e na fôrma, com o requadro embaixo", 110)
        if k == 0:
            imagem.save(os.path.join(saida, "AS.9s-3d.png"))
    paleta = [q.quantize(128) for q in quadros]
    paleta[0].save(os.path.join(saida, "AS.9s-uso.gif"), save_all=True, append_images=paleta[1:], duration=tempos, loop=0)
    sys.stdout.flush()
    os._exit(0)
