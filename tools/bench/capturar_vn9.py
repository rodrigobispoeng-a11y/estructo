"""VN.9: capturas da força por parafuso na calculadora de vento. QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn9.py <pasta>"""
import os
import sys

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
    for nome in ("Edificação", "Vento", "Aberturas"):                       # recolhidas, para a da telha aparecer inteira
        c.secoes[nome].botao.click()
    atende = cv.DadosVento(parafusos=5, tracao_parafuso=12.36)
    termica = cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=10.0, telha="Isotelha trapezoidal 1000, PIR 30 mm", balanco_telha=0.6)
    obstruida = cv.DadosVento(tipo=cv.ISOLADA_DUAS, largura=10.0, obstrucao=True, parafusos=5, tracao_parafuso=12.36)
    for nome, dados in (("nao-atende", cv.DadosVento()), ("atende", atende), ("termoacustica", termica), ("obstrucao", obstruida)):
        c.definir_dados(dados)
        assert c.calcular(), c.erro.text()
        c.abas.setCurrentWidget(c.aba_telhas)
        for _ in range(20):
            app.processEvents()
        c.grab().save(os.path.join(saida, f"VN.9-{nome}.png"))
    sys.stdout.flush()
    os._exit(0)
