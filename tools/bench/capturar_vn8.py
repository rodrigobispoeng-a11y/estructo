"""VN.8: capturas das outras normas na calculadora de vento. QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn8.py <pasta>"""
import os
import sys
from dataclasses import replace

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.cargas import calculadora_vento as cv
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    c = CalculadoraVento(calcular_ao_abrir=False)
    c.show()
    marquise = cv.DadosVento(tipo=cv.MARQUISE, largura=2.5, comprimento=12.0, altura=3.2, inclinacao=8.0, altura_edificio=9.0)
    isolada = cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=10.0, norma="eurocode")
    for nome, dados, aba in (("marquise-asce", replace(marquise, norma="asce"), c.abas.widget(0)), ("marquise-asnzs", replace(marquise, norma="asnzs"), c.abas.widget(0)),
                             ("isolada-eurocode", isolada, c.abas.widget(0)), ("isolada-eurocode-telhas", isolada, c.aba_telhas)):
        c.definir_dados(dados)
        assert c.calcular(), c.erro.text()
        c.abas.setCurrentWidget(aba)
        for _ in range(20):
            app.processEvents()
        c.grab().save(os.path.join(saida, f"VN.8-{nome}.png"))
    sys.stdout.flush()
    os._exit(0)
