"""PRE.10e: capturas e GIF do aviso de resultado desatualizado no visualizador de esforços (pórtico espacial e grelha).

capturar_pre10e.py <pasta de saída>

Edifício de `etapas_pre_moldado.py`; as vigas do tipo passam de altura com a janela aberta. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys

if __name__ == "__main__":
    raiz, saida = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), os.path.abspath(sys.argv[1])
    sys.path.insert(0, raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PIL import Image
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.etapas_pre_moldado import edificio
    aplicar_tema(app)
    projeto, e = edificio(2, 1, 3, 2)
    e.nome = "Exemplo pré-moldado"
    v = VisualizadorEsforcos(projeto, e, "", "My", em_segundo_plano=False)
    v.resize(1440, 900)
    v.show()
    quadros = []

    def tirar(nome, segundos=2.0):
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
        caminho = os.path.join(saida, f"{nome}.png")
        fig.save(caminho)
        quadros.append((caminho, segundos))

    def altura(h):
        for pav in e.pavimentos:
            for viga in pav.vigas:
                viga.h = h
        projeto.registrar_alteracao()
        v.conferir_modelos()
        v.conferir_modelos()
    grelha = next(i for i in range(v.modelo.count()) if v.modelo.itemData(i) and not str(v.modelo.itemData(i)).startswith("@"))
    tirar("1-portico")
    altura(0.95)
    tirar("2-portico-desatualizado", 3.0)
    v.botao_recalcular.click()
    tirar("3-portico-recalculado")
    v.modelo.setCurrentIndex(grelha)
    altura(0.60)
    tirar("4-grelha-desatualizada", 3.0)
    v.botao_recalcular.click()
    tirar("5-grelha-recalculada")
    imagens = []
    for caminho, _s in quadros:
        with Image.open(caminho) as im:
            imagens.append(im.convert("RGB").resize((1440, 900), Image.LANCZOS).quantize(128))
    imagens[0].save(os.path.join(saida, "uso.gif"), save_all=True, append_images=imagens[1:], duration=[int(1000 * s) for _c, s in quadros], loop=0)
    os._exit(0)
