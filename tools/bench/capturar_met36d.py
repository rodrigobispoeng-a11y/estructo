"""MET.36d: a alça da posição que prende nas mesas, o enrijecedor avulso no pilar de altura variável e a perna de uma solda só.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met36d.py <pasta de saída>"""
import sys
import tempfile
import time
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
    from test_joelho_e_cumeeira_as4h import COLUNA, VIGA, Y, fazer, portico

    from estructo.aplicacoes import enrijecer_no_ponto as en
    from estructo.aplicacoes import soldas_no_desenho as sd
    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.alcas import SO_ESTA
    aplicar_tema(app)
    esquerdo, quadros, cursor = Qt.MouseButton.LeftButton, [], [QPoint(850, 560)]

    g = portico(COLUNA, VIGA)
    g.C1.fim = (0.0, Y, 8.0)
    fazer(g, lgm.JOELHO, g.C1, g.V1, enrijecer=False, espessura=16.0)
    fazer(g, lgm.JOELHO, g.C2, g.V2, espessura=16.0)
    janela = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    janela.definir_projeto(g.projeto)
    v = janela.abrir_vista_de_trabalho()
    v.resize(1700, 960)
    v.acao_rotulos.setChecked(False)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)
    v.usar("selecionar")
    e, q = janela.projeto.edificios[0], v.quadro_3d

    def olhar(alvo, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()

    def filmar(ms=140):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        foto_ = Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine())
        c = v.quadro.mapTo(v, cursor[0])                      # a captura da janela não traz o cursor
        ImageDraw.Draw(foto_).polygon([(c.x() + a, c.y() + b) for a, b in ((0, 0), (0, 22), (5, 17), (9, 26), (13, 24), (9, 16), (16, 16))], fill="black", outline="white")
        quadros.append((foto_.resize((1190, 672)), ms))

    def foto(nome):
        QTest.qWait(300)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met36d-{nome}.png"))

    def levar(ate: QPoint, passos=6):
        de = cursor[0]
        for k in range(1, passos + 1):
            cursor[0] = de + (ate - de) * (k / passos)
            QTest.mouseMove(q, cursor[0])
            QTest.qWait(60)
            filmar(120)

    def clicar():
        QTest.mouseClick(q, esquerdo, pos=cursor[0])
        QTest.qWait(80)

    [r] = en.retas(e, g.C1.id)
    altura = {m.nome: m.s for m in r.marcas}

    def em(s):
        return q._t(tuple(a + s * c for a, c in zip(r.inicio, r.eixo))).toPoint()  # noqa: SLF001
    # 1: o enrijecedor no pilar de altura variável
    olhar((0.55, Y, 5.75), 300.0, 285.0, 14.0)
    v.usar(lgm.ENRIJECEDORES)
    QTest.qWait(80)
    levar(em(4.95), 4)
    filmar(700)
    foto("1-pilar-de-altura-variavel")
    clicar()
    QTest.keyClick(q, Qt.Key.Key_Return)
    QTest.qWait(80)
    v.usar("selecionar")
    v._mostrar_ligacao(e.ligacoes_metalicas[-1], escolher=True)  # noqa: SLF001
    QTest.qWait(80)
    filmar(900)
    # 2: a alça que prende
    for k, mesa in enumerate(("na mesa de baixo de V1", "na mesa de cima de V1")):
        c, a = next((c, a) for c, a in q.editor._alcas if a.chave == "posicao")  # noqa: SLF001
        levar(c.toPoint(), 4)
        QTest.mousePress(q, esquerdo, pos=cursor[0])
        t0 = time.perf_counter()
        en.prende_a_alca(e, v.ligacao, a.ponto, a.valor)
        print(f"achar as marcas: {1000 * (time.perf_counter() - t0):.0f} ms")
        falta = altura[mesa] - a.valor / 1000 + 0.012
        anda = (q.editor.na_tela(tuple(p + falta * d for p, d in zip(a.ponto, a.direcao))) - c).toPoint()
        levar(cursor[0] + anda, 9)
        print(mesa, "→", q.editor.presa, q.editor.edicao.parametros["posicao"])
        filmar(1300)
        foto(f"{2 + k}-alca-{'baixo' if k == 0 else 'cima'}")
        QTest.mouseRelease(q, esquerdo, pos=cursor[0])
        QTest.qWait(80)
        filmar(900)
    # 3: a perna de uma solda só, no joelho
    x = next(x for x in e.ligacoes_metalicas if x.tipo == lgm.JOELHO and g.C2.id in x.pecas)
    s = next(s for s in sd.da_ligacao(e, x) if s.filete and sd.quem_manda(e, x, s)[1])
    olhar((19.6, Y, 5.9), 480.0, 245.0, 16.0)
    v._mostrar_ligacao(x, escolher=True)  # noqa: SLF001
    v._escolher_solda(s)  # noqa: SLF001
    QTest.qWait(80)
    filmar(1300)
    foto("4-perna-das-que-dividem")
    levar(next(b for b, chave, _n in q.editor._botoes if chave == SO_ESTA).center().toPoint(), 5)  # noqa: SLF001
    clicar()
    filmar(1100)
    for _k in range(2):
        mais = [b for b, chave, _n in q.editor._botoes if chave == "perna da solda"][-1]  # noqa: SLF001
        levar(mais.center().toPoint(), 3)
        clicar()
        filmar(500)
    filmar(1800)
    foto("5-perna-so-desta")
    print({k.nome: k.perna for k in sd.da_ligacao(e, next(y for y in e.ligacoes_metalicas if y.id == x.id))})
    quadros[0][0].save(saida / "met36d-uso.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]], duration=[ms for _im, ms in quadros], loop=0)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
