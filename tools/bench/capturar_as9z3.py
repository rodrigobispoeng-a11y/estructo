"""AS.9z3: capturas e GIF do comando único de abertura: poligonal na parede e retângulo na cobertura, com a telha recortada no 3D.

QT_SCALE_FACTOR=1.5 xvfb-run -a -s "-screen 0 2600x1600x24" python tools/bench/capturar_as9z3.py <pasta de saída>"""
import os
import sys


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_met20h import galpao
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed = galpao()
    vaos = [c for c in ed.conjuntos_metalicos if c.tipo in (cj.ABERTURA, cj.ABRIR)]
    cm.Historico(projeto).executar(cm.apagar(ed, [i for c in vaos for i in (*c.barras.values(), c.id)], propagar=True))
    print([(c.nome, c.tipo) for c in ed.conjuntos_metalicos])
    for c in [c for c in ed.conjuntos_metalicos if c.tipo in (cj.FECHAMENTO, cj.TERCAS)]:
        de = [i for i in c.barras.values() if any(b.id == i and b.funcao in ("Longarina", "Terça") for b in ed.barras_metalicas)]
        t = cj.COBRIR if c.tipo == cj.TERCAS else cj.REVESTIR
        cm.Historico(projeto).executar(cj.lancar(ed, cj.ConjuntoMetalico(cj.proximo_nome(ed, t), t, [], c.u, c.normal, de, {})))
    j = JanelaPrincipal()
    j.resize(1640, 940)
    j.show()
    j.definir_projeto(projeto)
    QTest.qWait(800)
    w = j.abrir_vista_de_trabalho()
    w.resize(1640, 940)
    w.show()
    w.caixa_nomes.setChecked(False)
    quadros = []

    def foto(nome, ms=1600, guardar=True):
        QTest.qWait(200)
        im = w.screen().grabWindow(w.winId()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        if guardar:
            im.save(os.path.join(saida, f"AS.9z3-{nome}.png"))
        q = Image.frombuffer("RGB", (im.width(), im.height()), im.constBits(), "raw", "RGB", im.bytesPerLine(), 1)
        quadros.append((q.resize((1230, round(1230 * im.height() / im.width())), Image.Resampling.LANCZOS), ms))
    w.abrir_vista(next(v for v in w.vistas if v.vertical and abs(v.normal[0]) > 0.9 and v.nome.endswith("P8")))
    w.usar(cj.ABERTURA)
    w.painel.forma_parede.setCurrentText(cj.POLIGONAL)
    foto("poligonal-na-parede", 1800)
    q = w.quadro

    def marcar(vertices, nome):
        for i, v in enumerate(vertices):
            q.apontar(q.na_tela(v))
            foto(f"{nome}-{i + 1}", 600, i == len(vertices) - 1)
            q.marcar(w.vista.no_espaco(*v))
    marcar([(w.vista.no_plano((0.0, a, 0.0))[0], z) for a, z in ((6.4, 1.5), (8.6, 1.5), (8.6, 2.4), (7.5, 3.1), (6.4, 2.4))], "vertice")
    QTest.keyClick(q, Qt.Key.Key_Return)
    print(w.macro and (w.macro.nome, w.macro.tipo, len(w.macro.pontos)), w.painel.resumo.text())
    foto("parede-aberta", 2400)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Cobertura"))
    w.usar(cj.ABERTURA)
    w.painel.forma_parede.setCurrentText(cj.RETANGULAR)
    foto("na-cobertura", 1500)
    marcar([(1.6, 6.5), (2.8, 8.2)], "canto")
    print(w.macro and (w.macro.nome, w.macro.tipo), w.painel.resumo.text(), w.statusBar().currentMessage())
    foto("cobertura-aberta", 2400)
    w.hide()
    j.activateWindow()
    w = j
    QTest.qWait(1500)
    foto("telha-recortada-no-3d", 2800)
    primeiro, *resto = [q for q, _ms in quadros]
    primeiro.save(os.path.join(saida, "AS.9z3-abertura-unica.gif"), save_all=True, append_images=resto, duration=[ms for _q, ms in quadros], loop=0)
    sys.stdout.flush()
    os._exit(0)
