"""MET.44: a tesoura por dois pontos no 3D: o primeiro apoio, a prévia no cursor, o painel aberto, a tesoura criada e uma em cotas diferentes.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met44.py <pasta de saída>"""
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
    from test_macros_metalicas_met20d import _galpao

    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto, e = _galpao()
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.TESOURA)
    w.resize(1700, 960)
    QTest.qWait(300)
    q = w.quadro_3d
    q.olhar(60, 22)

    def foto(nome):
        QTest.qWait(400)
        app.primaryScreen().grabWindow(w.winId()).save(str(saida / f"met44-{nome}.png"))

    def mover(ponto):
        p = q._t(ponto)  # noqa: SLF001
        app.sendEvent(q, QMouseEvent(QEvent.Type.MouseMove, p, QPointF(q.mapToGlobal(p)), Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
        return p.toPoint()

    def clicar(ponto):
        QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover(ponto))
    QTest.qWait(300)
    clicar((0.0, 0.0, 6.0))
    mover((12.0, 0.0, 6.0))
    foto("1-segundo-ponto")
    clicar((12.0, 0.0, 6.0))
    foto("2-painel-aberto")
    w.painel.botao_aplicar.click()
    foto("3-criada")
    w.usar(cj.TESOURA)
    for texto in ("2;-8;4", "10;-2;6"):
        w.coordenada.setText(texto)
        w._ponto_digitado()  # noqa: SLF001
    q.enquadrar()
    foto("4-cotas-diferentes")
    print([(c.nome, len(c.barras)) for c in e.conjuntos_metalicos])


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
    sys.stdout.flush()
    os._exit(0)
