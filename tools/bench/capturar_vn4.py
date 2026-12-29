"""VN.4: capturas de cilindros, cúpulas e corpos de seção constante na calculadora de vento, e o GIF do uso.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn4.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtWidgets import QApplication

    from estructo.cargas import calculadora_vento as cv
    from estructo.cargas import vento_redondas as vr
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
        quadros.append(os.path.join(saida, f"VN.4-{nome}.png"))
        c.grab().save(quadros[-1])
    casos = {
        "silo": cv.DadosVento(nome="Silo", tipo=cv.CILINDRO, largura=10.0, altura=12.0, flecha=2.0, superficie=vr.RUGOSA_2),
        "reservatorio-cupula": cv.DadosVento(nome="Reservatório elevado", tipo=cv.CILINDRO, largura=8.0, altura=6.0, flecha=1.6, afastamento=12.0,
                                             cobertura=cv.TOPO_CUPULA, aberturas=cv.ESTANQUE),
        "tanque-aberto": cv.DadosVento(nome="Tanque aberto", tipo=cv.CILINDRO, largura=15.0, altura=8.0, cobertura=cv.TOPO_ABERTO),
        "chamine": cv.DadosVento(nome="Chaminé", tipo=cv.CILINDRO, largura=1.5, altura=30.0, cobertura=cv.TOPO_ABERTO, trechos=6),
        "tanque-deitado": cv.DadosVento(nome="Tanque deitado", tipo=cv.CILINDRO, largura=2.5, comprimento=9.0, afastamento=3.0, eixo_horizontal=True,
                                        aberturas=cv.ESTANQUE),
        "cupula": cv.DadosVento(nome="Cúpula", tipo=cv.CUPULA, largura=20.0, flecha=5.0),
        "corpo": cv.DadosVento(nome="Totem", tipo=cv.CORPO, largura=1.2, altura=12.0, secao="ponta_r12")}
    for nome, dados in casos.items():
        c.definir_dados(dados)
        assert c.calcular(), c.erro.text()
        c.abas.setCurrentIndex(0)
        foto(nome)
        c.abas.setCurrentWidget(c.forcas)
        foto(f"{nome}-forcas")
    imagens = [Image.open(q).convert("RGB").resize((1125, 705)).quantize(255) for q in quadros]
    imagens[0].save(os.path.join(saida, "VN.4-uso.gif"), save_all=True, append_images=imagens[1:], duration=1600, loop=0)
    sys.stdout.flush()
    os._exit(0)
