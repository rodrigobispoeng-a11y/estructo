"""SE.10b: capturas da bacia de recalques com tubulões, sapatas e um bloco sobre estacas, na janela da interação, no relatório e no visualizador.

xvfb-run python tools/bench/capturar_se10b.py <pasta de saída>

O edifício é o do `capturar_se6b2`, com quatro pilares passados para sapatas e dois para um bloco cada; a sondagem é inventada."""
import os
import sys
import time

if __name__ == "__main__":
    saida = os.path.abspath(sys.argv[1])
    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [os.path.dirname(os.path.dirname(aqui)), aqui]
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from capturar_se6b2 import projeto_exemplo
    from PySide6.QtCore import QLocale, QPoint
    from PySide6.QtGui import QImage, QPainter
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.modelo.elementos import BlocoEstacas
    from estructo.modelo.sapatas import sapata_sob_pilares
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto = projeto_exemplo()
    ed = projeto.edificios[0]
    fund = next(p for p in ed.pavimentos if p.tubuloes)
    for k, t in enumerate(list(fund.tubuloes)):
        if k % 3 == 1:
            fund.tubuloes.remove(t)
            fund.sapatas.append(sapata_sob_pilares(ed, fund.id, t.pilares, "Isolada", dimensoes=(1.8, 1.8), nome=f"S{k + 1}"))
        elif k in (0, 11):
            fund.tubuloes.remove(t)
            fund.blocos.append(BlocoEstacas(f"B{k + 1}", origem=t.origem, altura=0.70, contorno=[(-0.95, -0.45), (0.95, -0.45), (0.95, 0.45), (-0.95, 0.45)],
                                            estacas=[Estaca(n, x, 0.0, 0.40, comprimento=10.0) for n, x in (("E1", -0.5), ("E2", 0.5))], pilares=list(t.pilares)))
    principal = JanelaPrincipal()
    principal.definir_projeto(projeto)
    janela = principal.abrir_interacao_solo()
    janela.resize(1360, 900)
    t0 = time.perf_counter()
    janela.botao_processar.click()
    print(f"processado em {time.perf_counter() - t0:.1f} s: {janela.estado.text()}", flush=True)
    janela.abas.setCurrentWidget(janela.bacia)
    app.processEvents()
    janela.grab().save(os.path.join(saida, "1-janela.png"))
    for p in sorted(janela.modelo.rasas.apoios, key=lambda a: a.nome):
        print(p.nome, p.tipo, round(p.solo.kv), p.base.cota, flush=True)
    print("folhas:", janela.gravar_relatorio(os.path.join(saida, "relatorio.pdf")), flush=True)
    j = VisualizadorEsforcos(projeto, ed, "", "N", em_segundo_plano=False)
    j.resize(1500, 860)
    j.show()

    def esperar(s=0.6):
        fim = time.time() + s
        while time.time() < fim:
            app.processEvents()

    def capturar(nome):
        """A janela pelo Qt e, por cima, o quadro do OpenGL, que o `grab` não pega."""
        esperar()
        j.vista.desenhar_agora()
        foto, f = j.grab(), vtkWindowToImageFilter()
        f.SetInput(j.vista.renderer.ren.GetRenderWindow())
        f.ReadFrontBufferOff()
        f.Update()
        nx, ny, _ = f.GetOutput().GetDimensions()
        a = vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()).reshape(ny, nx, -1)[::-1, :, :3].copy()
        q = QImage(a.data, nx, ny, 3 * nx, QImage.Format.Format_RGB888)
        q.setDevicePixelRatio(foto.devicePixelRatio())
        p = QPainter(foto)
        p.drawImage(j.vista.mapTo(j, QPoint(0, 0)), q)
        p.end()
        foto.save(os.path.join(saida, nome + ".png"))
    esperar()
    j.acao_recalques.setChecked(True)
    print(j.titulo_dados.text(), flush=True)
    capturar("2-visualizador")
    j.vista.cubo_vistas._mover_para((0, 0, 1), (0, 1, 0))
    esperar(1.0)
    j.enquadrar_sapatas()
    capturar("3-visualizador-planta")
    os._exit(0)
