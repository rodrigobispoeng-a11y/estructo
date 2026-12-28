"""AS.9m: a calha do beiral no galpão da AS.9a: a planta e os detalhes em PDF, a janela da macro e o canto em 3D.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9m.py <pasta de saída> [Retangular|"Lado de fora inclinado"] [parede]

Com `parede` (AS.9q), o suporte escora também na longarina do alto."""
import copy
import os
import sys


def na_parede(ed, telha) -> None:
    """Liga a longarina no alto das paredes de lado e escora nela os suportes da calha."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    fechamento = copy.deepcopy(next(c for c in ed.conjuntos_metalicos if c.nome == "FE1"))
    fechamento.parametros["topo"] = True
    cm.aplicar(ed, cj.lancar(ed, fechamento))
    telha.parametros["apoio"] = cj.NA_TERCA_E_NA_PAREDE


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QScrollArea

    from vtkmodules.vtkIOImage import vtkPNGWriter
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.aplicacoes import metalica_desenho as md
    from estructo.desenho import saida_folha
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.janela import JanelaVista3D
    from tools.bench.capturar_as9a import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.9m-{nome}.png"))
    projeto, ed = galpao()
    telha = next(c for c in ed.conjuntos_metalicos if c.tipo == cj.COBRIR)
    telha.parametros["calha"] = sys.argv[2] if len(sys.argv) > 2 else cj.RETANGULAR
    if "parede" in sys.argv[3:]:
        na_parede(ed, telha)
    escolha = md.Escolha(desenhos=frozenset(f"{n} - {telha.nome}" for n in ("Planta de telhamento", "Detalhes do telhamento")))
    for d in md.documentos(ed, projeto.criterios, escolha)[0]:
        saida_folha.exportar_pdf_documento(d, os.path.join(saida, f"AS.9m-{d.nome.replace(' ', '-')}.pdf"))
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.COBRIR)
    w.resize(1750, 1000)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.abrir_macro(telha.id)
    for area in w.findChildren(QScrollArea):
        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
    foto(w, "macro")
    w.hide()
    j.hide()
    for nome, olho, alvo, altura in (("3d-canto", (-0.75, -0.8, -0.25), (-0.3, 0.6, 5.7), 1.1), ("3d-lateral", (-1.0, -0.9, 0.35), (0.0, 7.0, 3.6), 5.2)):
        v = JanelaVista3D(ed)
        v.resize(1700, 1000)
        v.show()
        QTest.qWait(5000)
        v.vista.desenhar_agora()                             # o primeiro quadro enquadra o edifício
        camera = v.vista.renderer.ren.GetActiveCamera()
        camera.ParallelProjectionOn()
        camera.SetFocalPoint(*alvo)
        camera.SetPosition(*(a + 20.0 * o for a, o in zip(alvo, olho)))
        camera.SetViewUp(0.0, 0.0, 1.0)
        camera.SetParallelScale(altura)
        v.vista.renderer.ren.ResetCameraClippingRange()
        v.vista.desenhar_agora()
        janela = v.vista.renderer.ren.GetRenderWindow()
        imagem = vtkWindowToImageFilter(input=janela, read_front_buffer=False)
        vtkPNGWriter(file_name=os.path.join(saida, f"AS.9m-{nome}.png"), input_connection=imagem.output_port).Write()
        v.hide()
    sys.stdout.flush()
    os._exit(0)
