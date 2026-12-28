"""VN.7: capturas das opções que vieram do Notus. QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1100x24" python tools/bench/capturar_vn7.py <pasta>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo.cargas import calculadora_vento as cv
    from estructo.normas.isopletas import ler_mapa
    from estructo_ui.janelas.calculadora_vento import CalculadoraVento, DialogoMapa
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)

    def foto(w, nome: str) -> None:
        for _ in range(20):
            app.processEvents()
        w.grab().save(os.path.join(saida, f"VN.7-{nome}.png"))
    c = CalculadoraVento(calcular_ao_abrir=False)
    c.show()
    marquise = cv.DadosVento(nome="Marquise", tipo=cv.MARQUISE, comprimento=12.0, largura=2.5, altura=3.2, inclinacao=8.0, altura_edificio=9.0)
    for nome, dados, caso in (("marquise", marquise, "Vento a 270°, edifício a sotavento"),
                              ("uma-agua-45", cv.DadosVento(tipo=cv.UMA_AGUA, inclinacao=12.0, s3_por_vida=True, vida_util=100.0), "Vento a 45°, pelo lado alto"),
                              ("isolada-obstrucao", cv.DadosVento(tipo=cv.ISOLADA_DUAS, comprimento=30.0, largura=12.0, altura=6.0, obstrucao=True, aba=0.6),
                               "Vento a 90°, obstrução a sotavento"),
                              ("platibanda", cv.DadosVento(nome="Galpão com platibanda", platibanda=2.2), "Vento a 90°")):
        c.definir_dados(dados)
        assert c.calcular(), c.erro.text()
        c.caso.setCurrentIndex(c.caso.findText(caso))
        foto(c, nome)
    mapa = DialogoMapa(ler_mapa(), c)
    mapa.show()
    mapa.busca.setText("foz do")
    foto(mapa, "municipio-busca")
    mapa._primeiro()
    foto(mapa, "municipio")
    sys.stdout.flush()
    os._exit(0)
