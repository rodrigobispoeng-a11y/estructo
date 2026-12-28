"""MET.28j: a cantoneira de ligação puxada no comprimento, e as cotas dos parafusos das duas abas. Fotos e filme.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met28j.py <pasta de saída>"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PIL import Image
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtGui import QImage
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_de_ligacao_met28 import galpao

    from estructo.modelo import ligacoes_modelo as lgm
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    esquerdo, quadros = Qt.MouseButton.LeftButton, []
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(galpao().projeto)
    v = j.abrir_vista_de_trabalho()
    v.resize(1700, 960)
    v.acao_rotulos.setChecked(False)
    v.abrir_3d()
    v.caixa_nomes.setChecked(False)
    e, q = j.projeto.edificios[0], v.quadro_3d

    def olhar(alvo, escala, giro, altura):
        q.olhar(giro, altura)
        q.grab()
        q._ajustar = False  # noqa: SLF001
        q.camera.alvo, q.camera.escala = alvo, escala
        q.update()

    def filmar(ms=140):
        app.processEvents()
        im = v.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
        quadros.append((Image.frombytes("RGB", (im.width(), im.height()), bytes(im.constBits()), "raw", "RGB", im.bytesPerLine()).resize((1190, 672)), ms))

    def foto(nome):
        QTest.qWait(500)
        app.primaryScreen().grabWindow(v.winId()).save(str(saida / f"met28j-{nome}.png"))

    def escolher(chave):
        v._peca_clicada(v.ligacao.criadas[chave], False)  # noqa: SLF001

    v1, p1 = e.pavimentos[1].vigas[0], e.pilares[0]
    cota = next(x.peca.a[2] for x in q.conteudo.pecas if x.peca.id == v1.id)
    olhar((0.1, 0.0, cota - 0.15), 1250.0, 60.0, 14.0)
    v.usar(lgm.CANTONEIRAS)
    v.definir_selecao({v1.id, p1.id})
    v._atualizar_ligacao()  # noqa: SLF001
    v.aplicar_ligacao()
    escolher("CL")
    foto("1-alcas")
    filmar(1300)
    c, a = next((c, a) for c, a in q.editor._alcas if a.chave == "altura" and a.direcao[2] < 0)  # noqa: SLF001
    fim = q._t(tuple(p - 0.04 * d for p, d in zip(a.ponto, a.direcao)))  # noqa: SLF001
    QTest.mousePress(q, esquerdo, pos=c.toPoint())
    for k in range(1, 9):
        QTest.mouseMove(q, (c + (fim - c) * (k / 8)).toPoint())
        QTest.qWait(15)
        filmar()
    foto("2-puxando")
    filmar(900)
    QTest.mouseRelease(q, esquerdo, pos=fim.toPoint())
    QTest.qWait(100)
    q.grab()
    filmar(1100)
    r = next(r for r, m in q.editor._cotas if m.chave == "altura")  # noqa: SLF001
    QTest.mouseClick(q, esquerdo, pos=r.center().toPoint())
    q.editor.campo.setText("230")
    foto("3-digitando")
    filmar(1100)
    QTest.keyClick(q.editor.campo, Qt.Key.Key_Return)
    filmar(1300)
    escolher("PF")
    foto("4-parafusos-na-viga")
    filmar(1500)
    olhar((0.1, 0.0, cota - 0.15), 1250.0, 25.0, 14.0)
    escolher("PA")
    foto("5-parafusos-no-apoio")
    filmar(1800)
    quadros[0][0].save(saida / "met28j-puxar-a-cantoneira.gif", save_all=True, append_images=[im for im, _ms in quadros[1:]],
                       duration=[ms for _im, ms in quadros], loop=0)


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
