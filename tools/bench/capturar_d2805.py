"""D-2805: os U que ligam o último degrau da espinha de peixe do modelo à viga, junto da viga de chegada: a prancha inteira, o corte A-A de
perto e a vista 3D de lado, de perto.

xvfb-run -a -s "-screen 0 1700x1100x24" python tools/bench/capturar_d2805.py <pasta de saída> <prefixo do nome>"""
import os
import sys
import time

if __name__ == "__main__":
    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [os.path.dirname(os.path.dirname(aqui)), aqui]
    from capturar_k9d7 import edificio_com_viga
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import detalhar as dtl
    from estructo.colisao import colocacao as co
    from estructo.colisao import ocorrencias as oc
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    saida, prefixo = sys.argv[1:3]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def espera(n=30):
        for _ in range(n):
            app.processEvents()
            time.sleep(0.02)

    proj, ed = edificio_com_viga("Espinha de peixe")
    (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
    c = co.do_documento(doc)
    print("avisos em 3D:", *(o.mensagem for o in oc.verificar(c.barras, c.hospedeiros, c.contatos)), sep="\n  ")
    print(*{f"N{o.ferro.marca} {o.ferro.quantidade} C={o.ferro.comprimento_cm}" for o in doc.objetos if o.ferro}, sep="; ")

    vista = VistaDocumento(doc)
    app.processEvents()

    def prancha(nome, r0, pixels_por_metro):
        img = QImage(int(r0.width() * pixels_por_metro), int(r0.height() * pixels_por_metro), QImage.Format.Format_RGB32)
        img.fill(QColor("#111827"))
        q = QPainter(img)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.translate(0, img.height())
        q.scale(1, -1)
        vista.cena.render(q, QRectF(img.rect()), r0)
        q.end()
        img.save(os.path.join(saida, f"{prefixo}-{nome}.png"))
    prancha("prancha", vista.cena.itemsBoundingRect(), 1000 / doc.escala * 6)
    # os U no corte A-A: as retas do conjunto da última marca; a mais à direita é a do último degrau
    marca = max(b.marca for b in c.barras)
    retas = [o.primitiva.pontos for o in doc.objetos if o.conjunto == f"N{marca}" and o.primitiva and len(o.primitiva.pontos) == 2]
    x, y = max((p for r in retas for p in r), key=lambda p: p[0])
    prancha("corte", QRectF(x - 0.85, y - 0.45, 1.25, 1.0), 1000)

    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo="E1", contatos=c.contatos)
    j.resize(1600, 1000)
    j.show()
    espera()
    j.cor.setCurrentIndex(j.cor.findData("funcao"))
    ren = j.vista.renderer.ren
    cam = ren.GetActiveCamera()
    cam.SetFocalPoint(4.05, 0.0, 2.45)
    cam.SetPosition(4.05, -8.0, 2.45)
    cam.SetViewUp(0, 0, 1)
    cam.ParallelProjectionOn()
    cam.SetParallelScale(0.55)
    ren.ResetCameraClippingRange()
    espera()
    j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"{prefixo}-3d.png"))
    j.close()
