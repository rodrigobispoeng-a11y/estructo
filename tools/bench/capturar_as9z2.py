"""AS.9z2: capturas e GIF do fechamento marcado por poligonal num plano de trabalho afastado dos pilares, e da telha que o segue.

QT_SCALE_FACTOR=1.5 xvfb-run -a -s "-screen 0 2600x1600x24" python tools/bench/capturar_as9z2.py <pasta de saída>"""
import os
import sys


def sem_paredes():
    """O galpão da MET.20h com a cobertura e sem os fechamentos."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from tools.bench.capturar_met20h import galpao
    p, e = galpao()
    saem = [c for c in e.conjuntos_metalicos if c.tipo in (cj.FECHAMENTO, cj.ABERTURA, cj.REVESTIR)]
    cm.Historico(p).executar(cm.apagar(e, [i for c in saem for i in (*c.barras.values(), c.id)], propagar=True))
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PIL import Image
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro as qd
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    projeto, ed = sem_paredes()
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
            im.save(os.path.join(saida, f"AS.9z2-{nome}.png"))
        q = Image.frombuffer("RGB", (im.width(), im.height()), im.constBits(), "raw", "RGB", im.bytesPerLine(), 1)
        quadros.append((q.resize((1230, round(1230 * im.height() / im.width())), Image.Resampling.LANCZOS), ms))
    largura = max(p.x for p in ed.pilares)
    cumeeira = max(q[2] for b in ed.barras_metalicas if b.funcao in cj.APOIAM for q in (b.inicio, b.fim) if abs(q[1]) < 0.01)
    beiral = min(q[2] for b in ed.barras_metalicas if b.funcao in cj.APOIAM for q in (b.inicio, b.fim) if abs(q[1]) < 0.01)
    print(largura, beiral, cumeeira)
    w._criar_plano(qd.PLANO_2, [(0.0, -0.35, 0.0), (largura, -0.35, 0.0)])  # noqa: SLF001
    w.usar(cj.FECHAMENTO)
    w.painel.forma_parede.setCurrentText(cj.POLIGONAL)
    foto("poligonal-escolhida", 1800)
    q = w.quadro
    vertices = [(0.0, 0.0), (largura, 0.0), (largura, beiral), (largura / 2, cumeeira), (0.0, beiral)]
    for i, v in enumerate(vertices):
        q.apontar(q.na_tela(v))
        foto(f"vertice-{i + 1}", 600, i == 4)
        q.marcar(w.vista.no_espaco(*v))
    QTest.keyClick(q, Qt.Key.Key_Return)
    print(w.macro and (w.macro.nome, w.macro.parametros["afastar"], len(w.macro.barras)), w.painel.resumo.text())
    foto("lancada", 2400)
    f = w.macro
    longarinas = [b.id for b in ed.barras_metalicas if b.funcao == "Longarina" and b.id in f.barras.values()]
    projeto_h = cj.lancar(ed, cj.ConjuntoMetalico(cj.proximo_nome(ed, cj.REVESTIR), cj.REVESTIR, [], f.u, f.normal, longarinas, {}))
    w.executor(projeto_h)
    w.recarregar()
    w.usar(qd.SELECIONAR)
    foto("com-a-telha", 1200, False)
    w.hide()
    j.activateWindow()
    w = j
    QTest.qWait(1500)
    foto("telha-no-3d", 2800)
    primeiro, *resto = [q for q, _ms in quadros]
    primeiro.save(os.path.join(saida, "AS.9z2-fechamento-poligonal.gif"), save_all=True, append_images=resto, duration=[ms for _q, ms in quadros], loop=0)
    sys.stdout.flush()
    os._exit(0)
