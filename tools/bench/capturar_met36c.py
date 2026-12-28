"""MET.36c: o enrijecedor que prende na mesa da viga inclinada e a posição dele digitada na cota do desenho.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met36c.py <pasta de saída>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PIL import Image, ImageDraw
    from PySide6.QtCore import QPoint, QSettings, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_joelho_e_cumeeira_as4h import VIGA, W, Y, fazer, portico

    from estructo.aplicacoes import enrijecer_no_ponto as en
    from estructo.aplicacoes import puxar_ligacao as px
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    esquerdo, quadros, cursor = Qt.MouseButton.LeftButton, [], [None]

    def abrir(projeto):
        j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
        j.definir_projeto(projeto)
        v = j.abrir_vista_de_trabalho()
        v.resize(1700, 960)
        v.acao_rotulos.setChecked(False)
        v.abrir_3d()
        v.caixa_nomes.setChecked(False)
        v.usar("selecionar")
        return j, j.projeto.edificios[0], v, v.quadro_3d

    def olhar(q, alvo, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()

    def filmar(v, ms=140):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        foto = Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())
        c = v.quadro.mapTo(v, cursor[0] or QPoint(0, 0))      # a captura da janela não traz o cursor
        ImageDraw.Draw(foto).polygon([(c.x() + a, c.y() + b) for a, b in ((0, 0), (0, 22), (5, 17), (9, 26), (13, 24), (9, 16), (16, 16))], fill="black", outline="white")
        quadros.append((foto.resize((1190, 672)), ms))

    def foto(v, nome):
        QTest.qWait(400)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met36c-{nome}.png"))

    def levar(v, q, ate: QPoint, passos=6):
        de = cursor[0] or QPoint(q.width() // 2, q.height() - 60)
        for k in range(1, passos + 1):
            cursor[0] = de + (ate - de) * (k / passos)
            QTest.mouseMove(q, cursor[0])
            QTest.qWait(60)
            filmar(v, 120)

    def clicar(q):
        QTest.mouseClick(q, esquerdo, pos=cursor[0])
        QTest.qWait(80)

    g = portico(W, VIGA)
    g.C1.fim = (0.0, Y, 8.0)
    fazer(g, lgm.JOELHO, g.C1, g.V1, enrijecer=False)         # a viga encosta na chapa, e os enrijecedores vão à mão
    _j, e, v, q = abrir(g.projeto)
    [r] = en.retas(e, g.C1.id)
    altura = {m.nome: m.s for m in r.marcas}

    def em(s):
        return q._t(tuple(a + s * c for a, c in zip(r.inicio, r.eixo))).toPoint()  # noqa: SLF001
    olhar(q, (0.45, Y, 5.45), 400.0, 285.0, 14.0)
    v.usar(lgm.ENRIJECEDORES)
    QTest.qWait(80)
    levar(v, q, em(4.95), 3)
    levar(v, q, em(altura["na mesa de baixo de V1"] + 0.005), 6)
    filmar(v, 1100)
    foto(v, "1-mesa-de-baixo")
    clicar(q)
    QTest.keyClick(q, Qt.Key.Key_Return)
    QTest.qWait(80)
    filmar(v, 900)
    v.usar(lgm.ENRIJECEDORES)
    levar(v, q, em(altura["na mesa de cima de V1"] + 0.004), 6)
    filmar(v, 1100)
    foto(v, "2-mesa-de-cima")
    clicar(q)
    QTest.keyClick(q, Qt.Key.Key_Return)
    QTest.qWait(80)
    filmar(v, 900)
    # um avulso abaixo da viga, na medida digitada
    v.usar(lgm.ENRIJECEDORES)
    levar(v, q, em(5.02), 6)
    clicar(q)
    QTest.keyClick(q, Qt.Key.Key_Return)
    QTest.qWait(80)
    v.usar("selecionar")
    v._mostrar_ligacao(e.ligacoes_metalicas[-1], escolher=True)  # noqa: SLF001
    QTest.qWait(80)
    filmar(v, 900)
    cota = lambda chave: next(c for c, m in q.editor._cotas if m.chave == chave).center().toPoint()  # noqa: E731, SLF001
    levar(v, q, cota("posicao"), 5)
    foto(v, "3-cotas")
    clicar(q)
    q.editor.campo.setText("4800")
    filmar(v, 1000)
    foto(v, "4-digitando")
    QTest.keyClick(q.editor.campo, Qt.Key.Key_Return)
    QTest.qWait(80)
    filmar(v, 1500)
    levar(v, q, cota(px.DO_FIM), 6)
    clicar(q)
    q.editor.campo.setText("3000")
    filmar(v, 1000)
    QTest.keyClick(q.editor.campo, Qt.Key.Key_Return)
    QTest.qWait(80)
    filmar(v, 1800)
    foto(v, "5-pelo-fim")
    quadros[0][0].save(saida / "met36c-enrijecedor.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
