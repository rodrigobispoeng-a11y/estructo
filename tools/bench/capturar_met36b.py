"""MET.36b: o enrijecedor posto no ponto do 3D, o choque em vermelho ao puxá-lo e a perna mudada com um clique na solda.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met36b.py <pasta de saída>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PIL import Image
    from PySide6.QtCore import QPoint, QSettings, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_joelho_e_cumeeira_as4h import fazer as fazer_portico
    from test_joelho_e_cumeeira_as4h import portico
    from test_macros_de_ligacao_met28 import fazer, galpao

    from estructo.aplicacoes import enrijecer_no_ponto as en
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    esquerdo = Qt.MouseButton.LeftButton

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

    quadros = []                                              # do filme: (imagem, ms)
    cursor = [None]

    def filmar(v, ms=140):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        foto = Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())
        if cursor[0] is not None:                             # a captura da janela não traz o cursor
            from PIL import ImageDraw
            c = v.quadro.mapTo(v, cursor[0])
            ImageDraw.Draw(foto).polygon([(c.x() + a, c.y() + b) for a, b in ((0, 0), (0, 22), (5, 17), (9, 26), (13, 24), (9, 16), (16, 16))], fill="black", outline="white")
        quadros.append((foto.resize((1190, 672)), ms))

    def foto(v, nome):
        QTest.qWait(400)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met36b-{nome}.png"))

    def levar(v, q, ate: QPoint, passos=6, ms=120):
        """O cursor até lá, filmando."""
        de = cursor[0] or QPoint(q.width() // 2, q.height() - 60)
        for k in range(1, passos + 1):
            cursor[0] = de + (ate - de) * (k / passos)
            QTest.mouseMove(q, cursor[0])
            QTest.qWait(60)
            filmar(v, ms)

    def clicar(q):
        QTest.mouseClick(q, esquerdo, pos=cursor[0])
        QTest.qWait(80)

    # o enrijecedor, no ponto
    _j, e, v, q = abrir(galpao().projeto)
    v1 = e.pavimentos[1].vigas[0]
    [r] = en.retas(e, v1.id)

    def em(s):
        return q._t(tuple(a + s * c for a, c in zip(r.inicio, r.eixo))).toPoint()  # noqa: SLF001
    olhar(q, (2.35, 0.1, r.inicio[2] - 0.05), 620.0, 160.0, 28.0)
    v.usar(lgm.ENRIJECEDORES)
    QTest.qWait(80)
    filmar(v, 700)
    levar(v, q, em(1.75), 4)
    levar(v, q, em(2.55), 8)
    foto(v, "1-no-ponto")
    levar(v, q, em(2.30), 3)
    clicar(q)
    filmar(v, 900)
    QTest.keyClick(q, Qt.Key.Key_Return)
    QTest.qWait(80)
    filmar(v, 1000)
    # puxar até bater na V3, e voltar
    c, a = next((c, a) for c, a in q.editor._alcas if a.chave == "posicao")  # noqa: SLF001
    levar(v, q, c.toPoint(), 4)
    QTest.mousePress(q, esquerdo, pos=cursor[0])
    d = q._t(tuple(p + b for p, b in zip(a.ponto, a.direcao))) - c  # noqa: SLF001
    sentido = 1 if a.ganho > 0 else -1
    levar(v, q, (c + d * (0.70 * sentido)).toPoint(), 14)
    filmar(v, 1300)
    foto(v, "2-choque")
    levar(v, q, (c + d * (0.15 * sentido)).toPoint(), 8)
    QTest.mouseRelease(q, esquerdo, pos=cursor[0])
    QTest.qWait(80)
    filmar(v, 900)
    # a perna da solda
    solda = q.editor.soldas[0]
    alto = max(solda.linhas, key=lambda t: (t[0][2] + t[1][2], -abs(t[0][2] - t[1][2])))
    olhar(q, tuple((m + n) / 2 for m, n in zip(*alto)), 1300.0, 160.0, 28.0)
    QTest.qWait(80)
    alvo = q._t(tuple((m + n) / 2 for m, n in zip(*alto))).toPoint()  # noqa: SLF001
    levar(v, q, alvo)
    foto(v, "3-solda-sob-o-cursor")
    clicar(q)
    filmar(v, 1100)
    mais = next(t for t, chave, n in q.editor._botoes if n == 6.0)  # noqa: SLF001
    levar(v, q, mais.center().toPoint(), 4)
    clicar(q)
    filmar(v, 700)
    valor = q.editor._cotas[-1][0]  # noqa: SLF001
    levar(v, q, valor.center().toPoint(), 3)
    clicar(q)
    q.editor.campo.setText("8")
    filmar(v, 900)
    foto(v, "4-perna")
    QTest.keyClick(q.editor.campo, Qt.Key.Key_Return)
    QTest.qWait(80)
    filmar(v, 1800)
    quadros[0][0].save(saida / "met36b-sem-sair-do-3d.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)

    # a perna abaixo da mínima, na chapa simples, e o joelho, em que uma perna vale para várias
    g = galpao()
    fazer(g, lgm.SIMPLES, g.v3, g.v1, perna=4.0)
    _j, e, v, q = abrir(g.projeto)
    x = e.ligacoes_metalicas[0]
    v._mostrar_ligacao(x)  # noqa: SLF001
    s = q.editor.soldas[0]
    olhar(q, s.linhas[0][0], 1100.0, 215.0, 25.0)
    v._escolher_solda(s)  # noqa: SLF001
    foto(v, "5-abaixo-da-minima")
    p = portico()
    fazer_portico(p, lgm.JOELHO, p.V1, p.C1, misula=lgm.MISULA_EMBAIXO)
    _j, e, v, q = abrir(p.projeto)
    v._mostrar_ligacao(e.ligacoes_metalicas[0])  # noqa: SLF001
    s = q.editor.soldas[0]
    olhar(q, s.linhas[0][0], 480.0, 262.0, 12.0)
    v._escolher_solda(s)  # noqa: SLF001
    foto(v, "6-joelho")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
