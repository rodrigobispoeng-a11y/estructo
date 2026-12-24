"""SE.10d: capturas da bacia de recalques no visualizador de esforços.

capturar_se10d.py <raiz do repo> <projeto .estr> <pasta de saída>

Acrescenta as duas sondagens inventadas do `capturar_se7`, liga «Recalques» no pórtico e grava a janela em perspectiva, em planta, noutra
combinação com todos os valores e com o limite de distorção apertado, em escala 2. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    sys.path[:0] = [raiz, os.path.dirname(os.path.abspath(__file__))]
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from capturar_se7 import CAMADAS, FUROS
    from PySide6.QtCore import QLocale, QPoint
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import Criterio
    from estructo.modelo import arquivo as arq
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from estructo_ui.tema.qt import aplicar_tema
    from vtkmodules.util.numpy_support import vtk_to_numpy
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    pav = next(p for p in edificio.pavimentos if p.blocos or p.sapatas)
    for nome, x, y, golpes in FUROS:
        pav.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                      camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    j = VisualizadorEsforcos(projeto, edificio, "", "N", em_segundo_plano=False)
    j.resize(1500, 860)
    j.show()

    def esperar(s=0.5):
        fim = time.time() + s
        while time.time() < fim:
            app.processEvents()

    def capturar(nome):
        """A janela pelo Qt e, por cima, o quadro do OpenGL, que o `grab` não pega."""
        esperar()
        j.vista.desenhar_agora()
        foto = j.grab()
        f = vtkWindowToImageFilter()
        f.SetInput(j.vista.renderer.ren.GetRenderWindow())
        f.ReadFrontBufferOff()
        f.Update()
        img = f.GetOutput()
        nx, ny, _ = img.GetDimensions()
        a = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(ny, nx, -1)[::-1, :, :3].copy()
        q = QImage(a.data, nx, ny, 3 * nx, QImage.Format.Format_RGB888)
        q.setDevicePixelRatio(foto.devicePixelRatio())
        p = QPainter(foto)
        p.drawImage(j.vista.mapTo(j, QPoint(0, 0)), q)
        p.end()
        foto.save(os.path.join(saida, nome + ".png"))
    esperar()
    t = time.perf_counter()
    j.acao_recalques.setChecked(True)
    print(f"ligado em {time.perf_counter() - t:.1f} s: {j.titulo_dados.text()}", flush=True)
    capturar("1-perspectiva")
    j.vista.cubo_vistas._mover_para((0, 0, 1), (0, 1, 0))
    esperar(1.0)
    j.enquadrar_sapatas()
    capturar("2-planta")
    if hasattr(j, "combinacao_bacia"):
        j.combinacao_bacia.setCurrentIndex(j.combinacao_bacia.count() - 1)
        next(a for a in j.acoes_valores.actions() if a.data() == "todos").trigger()
        capturar("3-combinacao-todos-os-valores")
        projeto.criterios += [Criterio("fundacoes_distorcao_limite", 2000.0, "edifício", edificio.id),
                              Criterio("fundacoes_recalque_limite", 5.0, "edifício", edificio.id)]
        next(a for a in j.acoes_valores.actions() if a.data() == "extremos").trigger()
        j.acao_recalques.setChecked(False)
        j.acao_recalques.setChecked(True)
        capturar("4-limites-apertados")
    os._exit(0)
