"""MET.44c: o croqui do pilar treliçado: aberto a partir da macro, afinando no topo com a atenção, a travessa arrastada com painéis desiguais, só com travessas e o
resultado no 3D, com quatro banzos.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met44c.py <pasta de saída>"""
import os
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PySide6.QtCore import QEvent, QPointF, QSettings, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_macros_metalicas_met20d import _galpao, _por

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo import croqui_trelica as cq
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro_croqui as qc
    from estructo_ui.vista_trabalho.croqui import JanelaCroqui
    aplicar_tema(app)
    projeto, e = _galpao()
    _por(e, cj.PILAR, [(4.0, 0.0, 0.0), (4.0, 0.0, 6.0)], trelicado=cj.MONTANTES, painel=0.75, banzos="4", quantidade=4, afastamento=5.0)
    _por(e, cj.TESOURA, [(4.0, 0.0, 6.0), (12.0, 0.0, 6.0)], quantidade=4, afastamento=5.0, altura=0.6)
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(projeto)
    w = j.abrir_vista_de_trabalho()
    w.resize(1700, 960)
    w.abrir_macro(e.conjuntos_metalicos[0].id)
    d = JanelaCroqui(e, w.macro, w)
    d.resize(1500, 860)
    d.show()
    q = d.quadro

    def foto(nome, janela=d):
        QTest.qWait(300)
        app.primaryScreen().grabWindow(janela.winId()).save(str(saida / f"met44c-{nome}.png"))

    def mover(ponto, botao=Qt.MouseButton.NoButton):
        p = q.na_tela(ponto)
        app.sendEvent(q, QMouseEvent(QEvent.Type.MouseMove, p, QPointF(q.mapToGlobal(p)), Qt.MouseButton.NoButton, botao, Qt.KeyboardModifier.NoModifier))
        return p.toPoint()

    def arrastar(de, para, solta=True):
        QTest.mousePress(q, Qt.MouseButton.LeftButton, pos=mover(de))
        mover(((de[0] + para[0]) / 2, (de[1] + para[1]) / 2), Qt.MouseButton.LeftButton)
        p = mover(para, Qt.MouseButton.LeftButton)
        if solta:
            QTest.mouseRelease(q, Qt.MouseButton.LeftButton, pos=p)
        return p
    foto("1-aberto")
    p = arrastar((3.0, 0.1), (3.25, 0.1), solta=False)
    foto("2-travessa-arrastada")
    QTest.mouseRelease(q, Qt.MouseButton.LeftButton, pos=p)
    d.altura_apoio.definir_valor(0.90)
    d._fazer(lambda c: cq.mudar_largura_na_base(c, 0.90))  # noqa: SLF001
    d._fazer(lambda c: cq.mudar_largura_no_topo(c, 0.50))  # noqa: SLF001
    QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover((3.5, cq.altura_em(d.croqui.barras["BS1"], 3.5))))
    foto("3-afinando-no-topo")
    guardado = d.croqui
    d._fazer(lambda c: cq.mudar_largura_no_topo(cq.apagar(c, [k for k in c.barras if k[0] in "MD"]), 0.90))  # noqa: SLF001
    d.espacos.setValue(3)
    d.botao_dividir.click()
    for h in (0.0, 3.0):
        q.marcar((h, cq.altura_em(d.croqui.barras["BS1"], h)))
    q.selecao = frozenset(k for k in d.croqui.barras if k[0] in "MD")
    d.usar(qc.ESPELHAR)
    mover((3.0, cq.altura_em(d.croqui.barras["BS1"], 3.0)))
    foto("5-espelhar")
    d.croqui = guardado
    d.usar(qc.SELECIONAR)
    d.accept()
    w._lancar_macro(d.resultado())  # noqa: SLF001
    w.abrir_3d()
    QTest.qWait(300)
    w.quadro_3d.olhar(60, 22)
    w.definir_selecao(())
    foto("4-no-3d", w)
    print([(c.nome, len(c.barras), bool(c.croqui)) for c in e.conjuntos_metalicos], d.aviso.text())


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
    sys.stdout.flush()
    os._exit(0)
