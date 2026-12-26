"""AS.9e: capturas da longarina por fora do pilar: o oitão e a lateral na vista de trabalho, o canto no 3D e a planta do canto.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_as9e.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_as9a import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome):
        for _ in range(60):
            app.processEvents()
        w.screen().grabWindow(w.winId()).save(os.path.join(saida, f"AS.9e-{nome}.png"))
    projeto, ed = galpao()
    j = JanelaPrincipal()
    j.resize(1760, 1050)
    j.show()
    j.definir_projeto(projeto)
    foto(j, "janela")
    w = j.abrir_macro_metalica(cj.FECHAMENTO)
    w.resize(1750, 950)
    por_nome = {c.nome: c for c in ed.conjuntos_metalicos}
    w.abrir_vista(next(v for v in w.vistas if v.nome.startswith("Pilares") and {"P1", "P2"} <= set(v.nome.replace(",", " ").split())))
    w.abrir_macro(por_nome["FE2"].id)
    foto(w, "fechamento-no-oitao")
    w.hide()
    j.hide()

    from PySide6.QtTest import QTest

    from estructo_ui.vista3d.janela import JanelaVista3D

    def do_canto(edificio, nome, olho, alvo, altura) -> None:
        v = JanelaVista3D(edificio)
        v.resize(1700, 1000)
        v.show()
        QTest.qWait(5000)
        camera = v.vista.renderer.ren.GetActiveCamera()
        camera.ParallelProjectionOn()
        camera.SetFocalPoint(*alvo)
        camera.SetPosition(*(a + 20.0 * o for a, o in zip(alvo, olho)))
        camera.SetViewUp(0.0, 1.0, 0.0) if abs(olho[2]) > 0.99 else camera.SetViewUp(0.0, 0.0, 1.0)
        camera.SetParallelScale(altura)
        v.vista.renderer.ren.ResetCameraClippingRange()
        v.vista.desenhar_agora()
        foto(v, nome)
        v.hide()
    do_canto(ed, "canto-por-fora", (-0.6, -0.7, 0.35), (0.0, 0.0, 5.6), 1.6)
    # sem o que fica por cima, o canto visto do alto: pilar, longarinas das duas paredes, telhas e a peça do canto
    ed.conjuntos_metalicos = [c for c in ed.conjuntos_metalicos if c.tipo not in (cj.COBRIR, cj.TESOURA, cj.TERCAS, cj.COBERTURA)]
    ficam = {i for c in ed.conjuntos_metalicos if c.tipo != cj.CORRENTES for i in c.barras.values()}
    ed.barras_metalicas = [b for b in ed.barras_metalicas if b.id in ficam]
    for pav in ed.pavimentos:
        pav.vigas = []
    do_canto(ed, "canto-do-alto", (0.0, 0.0, 1.0), (0.15, 0.15, 3.0), 0.62)
    do_canto(ed, "canto-por-dentro", (0.75, 0.6, 0.35), (0.3, 0.3, 4.2), 1.5)
    sys.stdout.flush()
    os._exit(0)
