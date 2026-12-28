"""AS.9o: a calha entre duas águas em duas naves: a folha em PDF, a janela das macros, o 3D e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9o.py <pasta de saída>"""
import copy
import math
import os
import sys

TAMANHO, ALVO = (960, 560), (12.0, 2.5, 6.40)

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
    from tests.test_calha_entre_aguas_as9o import naves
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

    projeto, ed, tercas, telha = naves()
    escolha = md.Escolha(desenhos=frozenset(f"{n} - {telha.nome}" for n in ("Planta de telhamento", "Detalhes do telhamento")))
    for d in md.documentos(ed, projeto.criterios, escolha)[0]:
        saida_folha.exportar_pdf_documento(d, os.path.join(saida, f"AS.9o-{d.nome.replace(' ', '-')}.pdf"))

    j = JanelaPrincipal()
    j.resize(1700, 1000)
    j.show()
    j.definir_projeto(projeto)
    passos = ((cj.TERCAS, tercas, {"calha": cj.UMA}, "Terças: uma só na linha da calha", False), (cj.TERCAS, tercas, {"calha": cj.DUAS}, "Escolha «Uma de cada lado» na calha entre águas", False),
              (cj.COBRIR, telha, {"rincao": cj.SEM_CALHA}, "Telha da cobertura: parte sem calha", True), (cj.COBRIR, telha, {"rincao": cj.RETANGULAR}, "Escolha a calha entre águas: suporte e vazão pela conta", True))
    for tipo, macro, muda, texto, embaixo in passos:
        w = j.abrir_macro_metalica(tipo)
        w.resize(1600, 930)
        w.show()
        w.raise_()
        w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
        macro.parametros = {**copy.deepcopy(macro.parametros), **muda}
        w.abrir_macro(macro.id)
        for area in w.findChildren(QScrollArea):
            area.verticalScrollBar().setValue(area.verticalScrollBar().maximum() if embaixo else 0)
        for _ in range(60):
            app.processEvents()
        q = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        imagem = Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1)
        quadro(imagem, texto, 2400)
        if muda in ({"calha": cj.DUAS}, {"rincao": cj.RETANGULAR}):
            imagem.save(os.path.join(saida, f"AS.9o-macro-{'telha' if embaixo else 'tercas'}.png"))
        if macro is telha and muda.get("rincao") == cj.RETANGULAR or macro is tercas and muda["calha"] == cj.DUAS:
            w.hide()
    j.hide()
    volta = [math.radians(-90 + 30 * math.sin(2 * math.pi * k / 30)) for k in range(30)]
    cenas = (({"calha": cj.UMA}, {"rincao": cj.SEM_CALHA}, volta[:1], "Antes: uma terça no eixo e a calha só em metros", 2000),
             ({}, {}, volta, "Calha com suportes nas duas terças e a escora embaixo", 120))
    for das_tercas, da_telha, angulos, texto, ms in cenas:
        v = JanelaVista3D(naves(das_tercas, da_telha)[1])
        v.resize(1500, 900)
        v.show()
        QTest.qWait(4000)
        v.vista.desenhar_agora()                             # o primeiro quadro enquadra o edifício
        cena = v.vista.renderer.ren
        camera = cena.GetActiveCamera()
        camera.ParallelProjectionOn()
        for k, a in enumerate(angulos):
            camera.SetFocalPoint(*ALVO)
            camera.SetPosition(ALVO[0] + 20 * math.cos(a), ALVO[1] + 20 * math.sin(a), ALVO[2] - 3.0)
            camera.SetViewUp(0.0, 0.0, 1.0)
            camera.SetParallelScale(0.45)
            v.vista.desenhar_agora()
            camera.SetClippingRange(20.0, 60.0)              # corta o que está na frente: aparece a seção da calha
            cena.GetRenderWindow().Render()
            filtro = vtkWindowToImageFilter(input=cena.GetRenderWindow(), read_front_buffer=False)
            filtro.Update()
            largura, altura, _n = filtro.GetOutput().GetDimensions()
            pontos = vtk_to_numpy(filtro.GetOutput().GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3]
            imagem = Image.fromarray(pontos.copy())
            quadro(imagem, texto, ms)
            if ms < 1000 and k == 0:
                imagem.save(os.path.join(saida, "AS.9o-3d.png"))
        v.hide()
    paleta = [q.quantize(128) for q in quadros]
    paleta[0].save(os.path.join(saida, "AS.9o-uso.gif"), save_all=True, append_images=paleta[1:], duration=tempos, loop=0)
    sys.stdout.flush()
    os._exit(0)
