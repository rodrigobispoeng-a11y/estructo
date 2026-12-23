"""K.9d2: capturas da janela das escadas especiais.

xvfb-run -s "-screen 0 1700x1100x24" python tools/bench/capturar_k9d2.py <pasta de saída> [nomes...]"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    saida, so = sys.argv[1], sys.argv[2:]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    from estructo_ui.tema.qt import aplicar_tema
    app = QApplication.instance() or QApplication([])
    aplicar_tema(app)
    j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
    j.show()

    def girar():
        for _ in range(12):
            app.processEvents()
    casos = {"helicoidal-M11": ("Helicoidal", "m11", "elu", {}),
             "helicoidal-deformada": ("Helicoidal", "uz", "els", {"deformada": True}),
             "L-N11-eixos": ("Em L", "n11", "els", {"eixos": True}),
             "U-M11": ("Em U", "m11", "elu", {}),
             "balanco-deslocamento": ("Balanço", "u", "g", {"deformada": True}),
             "viga-central-M22": ("Viga central", "m22", "elu", {})}
    for nome, (tipo, grandeza, comb, caixas) in casos.items():
        if so and nome not in so:
            continue
        j.escolher_tipo(tipo)
        j.grandeza.setCurrentIndex(j.grandeza.findData(grandeza))
        j.combinacao.setCurrentIndex(j.combinacao.findData(comb))
        for c in ("deformada", "eixos"):
            getattr(j, c).setChecked(caixas.get(c, False))
        girar()
        assert j.calcular(), j.erro.text()
        girar()
        if nome == "helicoidal-M11":
            x, y = (int(v) for v in j.vista.pixel_do_ponto(j.vista._centro(len(j.malha.cascas) // 2 + 3)))
            print(repr(j.vista.preselecionar_no_pixel(x, y)))
        j.vista.desenhar_agora()
        girar()
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, f"K9d2-{nome}.png"))
    j.close()
