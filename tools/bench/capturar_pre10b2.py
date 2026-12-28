"""PRE.10b2: capturas da janela de estabilidade e do visualizador de esforços com as etapas de montagem, no edifício de `etapas_pre_moldado.py`.

capturar_pre10b2.py <pasta de saída>

Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys

if __name__ == "__main__":
    raiz, saida = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), os.path.abspath(sys.argv[1])
    sys.path.insert(0, raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.analitico import estabilidade_guardada as eg
    from estructo_ui.janelas.estabilidade_global import JanelaEstabilidadeGlobal
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.etapas_pre_moldado import edificio
    aplicar_tema(app)
    projeto, e = edificio(2, 2, 4, 3)
    e.nome = "Exemplo pré-moldado"
    e.pre_moldado.etapas[1].vento, e.pre_moldado.etapas[1].desaprumo = 0.0, True
    janela = JanelaEstabilidadeGlobal(eg.calcular(projeto, e), e.nome, None, eg.das_etapas(projeto, e))
    janela.resize(1440, 860)
    janela.show()
    for k, nome in ((0, "1-estabilidade-acabada"), (1, "2-estabilidade-etapa-1")):
        janela.situacoes.setCurrentItem(janela.situacoes.topLevelItem(k))
        app.processEvents()
        janela.grab().save(os.path.join(saida, nome + ".png"))
    v = VisualizadorEsforcos(projeto, e, "", "My", em_segundo_plano=False)
    v.resize(1500, 900)
    v.show()
    v.acao_solido.setChecked(True)
    v.vista._concluir_recorte()                                                                # noqa: SLF001

    def capturar(nome):
        """A janela com a imagem do VTK no lugar da vista (o `grab` não pega o OpenGL)."""
        for _ in range(3):
            app.processEvents()
        v.vista.desenhar_agora()
        fig, f = v.grab(), vtkWindowToImageFilter()
        f.SetInput(v.vista.renderer.ren.GetRenderWindow())
        f.ReadFrontBufferOff()
        f.Update()
        largura, altura, _ = f.GetOutput().GetDimensions()
        dados = vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3].copy()
        canvas = v.vista.interator if hasattr(v.vista.interator, "mapTo") else v.vista
        p = QPainter(fig)
        p.drawImage(canvas.rect().translated(canvas.mapTo(v, canvas.rect().topLeft())),
                    QImage(dados.data, largura, altura, 3 * largura, QImage.Format.Format_RGB888))
        p.end()
        fig.save(os.path.join(saida, nome + ".png"))
    capturar("3-visualizador-acabada")
    v.modelo.setCurrentIndex(next(i for i in range(v.modelo.count()) if "Etapa 1" in v.modelo.itemText(i)))
    capturar("4-visualizador-etapa-1")
