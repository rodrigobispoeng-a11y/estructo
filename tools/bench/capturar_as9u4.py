"""AS.9u4: a cantoneira do contorno dos vãos da cobertura: a macro na vista de trabalho, o 3D antes e depois de «Importar ligações» (GIF) e as folhas.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9u4.py <pasta de saída>"""
import math
import os
import sys

TAMANHO = (960, 560)
FOLHAS = ("Planta da cobertura", "Quadro de nós", "Detalhe 03", "Detalhe 04", "Detalhe 05", "Detalhe 06", "Chapa CH1", "Chapa CH2", "BR1", "Lista de material")

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image, ImageDraw, ImageFont
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.aplicacoes import importar_cantoneiras as ic
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import comandos as cm
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tests.test_aberturas_cobertura_as9d import VAO, _com_vao, _das
    from tests.test_ligacao_requadro_as9u import _verificador
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    p, e, _t, c = _com_vao(VAO)
    resultado = _verificador(p, e).resultado()

    # a macro na vista de trabalho, com a primeira ponta do barrote
    j = JanelaPrincipal()
    j.definir_projeto(p)
    vista = j.abrir_vista_de_trabalho()
    vista.resize(1700, 960)
    vista.acao_rotulos.setChecked(False)
    vista.abrir_3d()
    b1 = _das(e, c)["B1"]
    apoio = next(a for x in resultado.ligacoes for q, a, _c in x.lugares if q == b1.id)
    vista.usar(lgm.CANTONEIRA)
    vista._pecas_da_ligacao({b1.id, apoio}, True)  # noqa: SLF001
    x0 = next(b for b in e.barras_metalicas if b.id == apoio).inicio[0]
    no, outra = sorted((b1.inicio, b1.fim), key=lambda q: abs(q[0] - x0))
    q = vista.quadro_3d
    q.olhar(235.0, 25.0)
    q.grab()
    q._ajustar = False  # noqa: SLF001
    q.camera.alvo, q.camera.escala = tuple(no), 900.0
    QTest.qWait(900)
    app.primaryScreen().grabWindow(vista.winId()).save(os.path.join(saida, "AS.9u4-macro.png"))
    vista.close()
    j.hide()

    letra, quadros, tempos = ImageFont.truetype("DejaVuSans.ttf", 20), [], []

    def cena(alvo, escala, angulos, altura, texto, ms):
        v = JanelaVista3D(e)
        v.resize(1100, 700)
        v.show()
        QTest.qWait(3000)
        v.vista.desenhar_agora()
        ren = v.vista.renderer.ren
        camera = ren.GetActiveCamera()
        camera.ParallelProjectionOn()
        for a in angulos:
            camera.SetFocalPoint(*alvo)
            camera.SetPosition(alvo[0] + 20 * math.cos(a), alvo[1] + 20 * math.sin(a), alvo[2] + altura)
            camera.SetViewUp(0.0, 0.0, 1.0)
            camera.SetParallelScale(escala)
            ren.ResetCameraClippingRange()
            v.vista.desenhar_agora()
            filtro = vtkWindowToImageFilter(input=ren.GetRenderWindow(), read_front_buffer=False)
            filtro.Update()
            dados = filtro.GetOutput()
            largura, alto, _n = dados.GetDimensions()
            imagem = Image.fromarray(vtk_to_numpy(dados.GetPointData().GetScalars()).reshape(alto, largura, -1)[::-1, :, :3].copy())
            folha = Image.new("RGB", (TAMANHO[0], TAMANHO[1] + 40), "white")
            imagem.thumbnail(TAMANHO)
            folha.paste(imagem, ((TAMANHO[0] - imagem.width) // 2, 0))
            ImageDraw.Draw(folha).text((14, TAMANHO[1] + 8), texto, fill="#202D29", font=letra)
            quadros.append(folha)
            tempos.append(ms)
        v.hide()

    volta = [math.radians(235 + 50 * math.sin(2 * math.pi * k / 30)) for k in range(30)]
    cena(outra, 0.35, volta[:1], 9.0, "Antes: o barrote encosta na terça, sem ligação", 1800)
    cm.aplicar(e, ic.importar(e, resultado).diferenca)
    cena(outra, 0.35, volta, 9.0, "Importar ligações: cantoneira, parafusos, furos e corte da peça", 120)
    cena((3.0, 7.5, 6.3), 1.9, volta[:1], 14.0, "As dez pontas do vão de uma vez", 2500)
    paleta = [x.quantize(128) for x in quadros]
    paleta[0].save(os.path.join(saida, "AS.9u4-importar.gif"), save_all=True, append_images=paleta[1:], duration=tempos, loop=0)
    quadros[1].save(os.path.join(saida, "AS.9u4-3d.png"))
    quadros[-1].save(os.path.join(saida, "AS.9u4-3d-vao.png"))
    for d in md.documentos(e, p.criterios)[0]:
        if d.nome in FOLHAS:
            saida_folha.exportar_pdf_documento(d, os.path.join(saida, f"AS.9u4-{d.nome}.pdf"), margem=25.0)
    sys.stdout.flush()
    os._exit(0)
