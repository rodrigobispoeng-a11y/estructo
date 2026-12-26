"""VN.6: capturas da calculadora de vento com o galpão aberto (ler do edifício e levar ao edifício), e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn6.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from estructo.cargas import calculadora_vento as cv
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_vento as jv
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_vento_cobertura_met21c2 import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, _e = galpao(ys=(-0.8, 0.0, 1.65, 3.3, 5.0, 6.7, 8.35, 10.0, 10.8), beiral=0.8)
    _e.vento.paredes = True
    j = JanelaPrincipal()
    j.definir_projeto(projeto)
    c = j.abrir_calculadora_vento()
    quadros: list[str] = []

    def foto(nome: str, w=None) -> None:
        for _ in range(20):
            app.processEvents()
        quadros.append(os.path.join(saida, f"VN.6-{nome}.png"))
        (w or c).grab().save(quadros[-1])
    while c.resultado is None:
        app.processEvents()
    foto("ler-do-edificio")
    c.v0.setValue(45.0)
    c.categoria.setCurrentIndex(c.categoria.findData("II"))
    c.aberturas.setCurrentIndex(c.aberturas.findData(cv.OPOSTAS_LATERAIS))

    def aceitar() -> None:
        dialogo = next(w for w in app.topLevelWidgets() if isinstance(w, jv.DialogoLevar) and w.isVisible())
        foto("confirmar", dialogo)
        dialogo.accept()
    QTimer.singleShot(1500, aceitar)
    assert c.levar_ao_edificio(), c.lido.text()
    foto("levado")
    tela = Image.new("RGB", (1500, 940), "white")
    imagens = []
    for q in quadros:
        im = Image.open(q).convert("RGB")
        im.thumbnail(tela.size)
        fundo = tela.copy()
        fundo.paste(im, ((tela.width - im.width) // 2, (tela.height - im.height) // 2))
        imagens.append(fundo.quantize(255))
    imagens[0].save(os.path.join(saida, "VN.6-uso.gif"), save_all=True, append_images=imagens[1:], duration=2200, loop=0)
    sys.stdout.flush()
    os._exit(0)
