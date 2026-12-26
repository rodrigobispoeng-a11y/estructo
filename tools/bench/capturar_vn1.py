"""VN.1: capturas da calculadora de vento, uma por tipo de edificação, e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn1.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from estructo.cargas import calculadora_vento as cv
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    c = CalculadoraVento()
    c.show()
    quadros: list[tuple[str, int]] = []

    def foto(nome: str, ms: int = 0) -> None:
        for _ in range(20):
            app.processEvents()
        caminho = os.path.join(saida, f"VN.1-{nome}.png")
        c.grab().save(caminho)
        if ms:
            quadros.append((caminho, ms))

    def escolher(caixa, chave) -> None:
        caixa.setCurrentIndex(caixa.findData(chave))
    foto("gif-0", 1800)
    c.caso.setCurrentIndex(0)
    foto("gif-1", 1500)
    c.caso.setCurrentIndex(1)
    c.cpi.setCurrentIndex(1)
    foto("gif-2", 1500)
    c.v0.setValue(45.0)
    foto("gif-3", 1200)
    c.calcular()
    foto("gif-4", 1500)
    escolher(c.aberturas, cv.DOMINANTE)
    c.calcular()
    foto("gif-5", 1800)
    for k, aba in enumerate((c.todos, c.forcas, c.locais), 6):
        c.abas.setCurrentWidget(aba)
        foto(f"gif-{k}", 1500)
    c.abas.setCurrentIndex(0)
    escolher(c.aberturas, cv.QUATRO)
    c.v0.setValue(40.0)
    for tipo in cv.TIPOS:
        c.largura.setValue(12.0 if tipo in cv.ISOLADAS else 20.0)
        c.altura.setValue(10.0 if tipo == cv.CALHA else 6.0)
        c.platibanda.setValue(0.8 if tipo == cv.CALHA else 0.0)
        escolher(c.tipo, tipo)
        assert c.calcular(), c.erro.text()
        foto(tipo, 1200)
    c.exportador.exportar_pdf(os.path.join(saida, "VN.1-memorial"))
    imagens = [Image.open(q).convert("RGB").resize((1125, 705)).quantize(255) for q, _ms in quadros]
    imagens[0].save(os.path.join(saida, "VN.1-uso.gif"), save_all=True, append_images=imagens[1:], duration=[ms for _q, ms in quadros], loop=0)
    for q, _ms in quadros:
        if "-gif-" in q:
            os.remove(q)
    sys.stdout.flush()
    os._exit(0)
