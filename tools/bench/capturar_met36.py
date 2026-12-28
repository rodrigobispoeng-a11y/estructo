"""MET.36: ligar duas vigas clicando nas duas, a chapa puxada pela alça, a cota digitada, os parafusos com − e +, e a mísula do joelho.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met36.py <pasta de saída>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_joelho_e_cumeeira_as4h import portico
    from test_macros_de_ligacao_met28 import galpao

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho.ligar import LIGAR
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
        return j, j.projeto.edificios[0], v, v.quadro_3d

    def olhar(q, alvo, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()

    quadros = []                                              # do filme: (imagem, ms)

    def filmar(v, ms=140):
        from PIL import Image
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        quadros.append((Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine()).resize((1190, 672)), ms))

    def foto(v, nome):
        QTest.qWait(500)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met36-{nome}.png"))

    def clicar(q, ponto):
        QTest.mouseClick(q, esquerdo, pos=q._t(ponto).toPoint())  # noqa: SLF001

    def puxar(q, chave, mm):
        """Até `mm`, sem soltar; devolve onde soltar."""
        c, a = next((c, a) for c, a in q.editor._alcas if a.chave == chave)  # noqa: SLF001
        fim = q._t(tuple(p + mm / 1000 * d for p, d in zip(a.ponto, a.direcao)))  # noqa: SLF001
        QTest.mousePress(q, esquerdo, pos=c.toPoint())
        for k in range(1, 9):
            QTest.mouseMove(q, (c + (fim - c) * (k / 8)).toPoint())
            QTest.qWait(15)
            filmar(v)
        return fim.toPoint()

    # viga na viga, com dois cliques e Enter
    _j, e, v, q = abrir(galpao().projeto)
    mez = e.pavimentos[1]
    v1 = mez.vigas[0]
    cota = next(x.peca.a[2] for x in q.conteudo.pecas if x.peca.id == v1.id)
    olhar(q, (3.0, 0.15, cota - 0.1), 620.0, 200.0, 25.0)
    v.usar(LIGAR)
    clicar(q, (2.55, 0.0, cota))
    clicar(q, (3.0, 0.75, cota))
    foto(v, "1-viga-na-viga")
    QTest.keyClick(q, Qt.Key.Key_Return)
    foto(v, "2-criada")

    # a chapa de topo no pilar: puxar, digitar, somar linhas
    olhar(q, (0.1, 0.0, cota - 0.24), 860.0, 25.0, 18.0)
    v.usar(LIGAR)
    filmar(v, 900)
    clicar(q, (0.0, 0.0, cota - 0.45))
    filmar(v, 1100)
    clicar(q, (0.45, 0.0, cota))
    filmar(v, 1300)
    QTest.keyClick(q, Qt.Key.Key_Return)
    foto(v, "3-alcas")
    filmar(v, 1300)
    onde = puxar(q, "sobra_baixo", 145.0)
    foto(v, "4-puxando")
    QTest.mouseRelease(q, esquerdo, pos=onde)
    QTest.qWait(100)
    q.grab()
    r = next(r for r, m in q.editor._cotas if m.chave == "largura")  # noqa: SLF001
    QTest.mouseClick(q, esquerdo, pos=r.center().toPoint())
    q.editor.campo.setText("200")
    foto(v, "5-digitando")
    filmar(v, 1100)
    QTest.keyClick(q.editor.campo, Qt.Key.Key_Return)
    filmar(v, 1300)
    v._peca_clicada(v.ligacao.criadas["PF"], False)  # noqa: SLF001
    foto(v, "6-parafusos")
    filmar(v, 1100)
    r = next(r for r, chave, n in q.editor._botoes if chave == "linhas" and n == 6)  # noqa: SLF001
    QTest.mouseClick(q, esquerdo, pos=r.center().toPoint())
    filmar(v, 1800)
    quadros[0][0].save(saida / "met36-ligar-e-puxar.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]],
                       duration=[ms for _im, ms in quadros], loop=0)

    # o joelho do pórtico
    _j, e, v, q = abrir(portico().projeto)
    b = {x.nome: x for x in e.barras_metalicas}
    olhar(q, (b["C1"].fim[0] + 0.5, b["C1"].fim[1], b["C1"].fim[2] - 0.2), 480.0, 262.0, 12.0)
    v.usar(LIGAR)
    v._peca_clicada(b["C1"].id, False)  # noqa: SLF001
    v._peca_clicada(b["V1"].id, False)  # noqa: SLF001
    v.painel_ligacao.campos["misula"].definir_valor(lgm.MISULA_EMBAIXO)
    v.painel_ligacao._ao_mudar()  # noqa: SLF001
    foto(v, "7-joelho")
    QTest.keyClick(q, Qt.Key.Key_Return)
    v._peca_clicada(v.ligacao.criadas["MA1"], False)  # noqa: SLF001
    foto(v, "8-misula")


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
