"""VN.5: capturas de barras, reticulados e torres na calculadora de vento, e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn5.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from estructo.cargas import calculadora_vento as cv
    from estructo.cargas import vento_reticulados as vt
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    c = CalculadoraVento(calcular_ao_abrir=False)
    c.show()
    quadros: list[str] = []

    def foto(nome: str) -> None:
        for _ in range(20):
            app.processEvents()
        quadros.append(os.path.join(saida, f"VN.5-{nome}.png"))
        c.grab().save(quadros[-1])
    casos = {
        "torre-diagonal": cv.DadosVento(nome="Torre", tipo=cv.TORRE, altura=30.0, largura=3.0, largura_topo=1.5, trechos=6, indice=0.18, indice_topo=0.25),
        "torre-triangular": cv.DadosVento(nome="Torre de tubos", tipo=cv.TORRE, secao_torre=vt.TRIANGULAR, altura=24.0, largura=1.8, largura_topo=1.0,
                                          trechos=4, barras=vt.CIRCULARES, barra=0.114, indice=0.2, indice_topo=0.25),
        "trelicas": cv.DadosVento(nome="Treliças paralelas", tipo=cv.RETICULADO, comprimento=18.0, altura=1.8, afastamento=6.0, planos=3, entre_planos=3.0,
                                  indice=0.25),
        "cantoneira": cv.DadosVento(nome="Cantoneira", tipo=cv.BARRA, perfil="l_de_canto", barra=0.1, comprimento=3.0),
        "viga-i": cv.DadosVento(nome="Viga I", tipo=cv.BARRA, perfil="i", barra=0.4, comprimento=9.0, afastamento=6.0, eixo_horizontal=True, extremos=cv.CONFINADO),
        "tubo": cv.DadosVento(nome="Tubo", tipo=cv.BARRA, barra=0.3, comprimento=8.0),
        "cabo": cv.DadosVento(nome="Cabo", tipo=cv.BARRA, perfil="cabo_fino", barra=0.02, comprimento=30.0, afastamento=12.0, eixo_horizontal=True,
                              angulo_corda=60.0)}
    for nome, dados in casos.items():
        c.definir_dados(dados)
        assert c.calcular(), c.erro.text()
        if nome == "torre-diagonal":
            foto("torre")
            c.caso.setCurrentIndex(1)
        if nome == "torre-triangular":
            for k in range(3):
                c.caso.setCurrentIndex(k)
                foto(f"{nome}-{k + 1}")
            continue
        foto(nome)
    imagens = [Image.open(q).convert("RGB").resize((1125, 705)).quantize(255) for q in quadros]
    imagens[0].save(os.path.join(saida, "VN.5-uso.gif"), save_all=True, append_images=imagens[1:], duration=1600, loop=0)
    sys.stdout.flush()
    os._exit(0)
