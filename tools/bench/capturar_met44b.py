"""MET.44b: o croqui da treliça: aberto a partir da tesoura, a barra sendo desenhada, a cumeeira arrastada, as medidas e cotas, a divisão em espaços iguais com a
atenção na barra fora do nó e o resultado no 3D.

QT_SCALE_FACTOR=2 xvfb-run -a -s "-screen 0 3520x2000x24" python tools/bench/capturar_met44b.py <pasta de saída>"""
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
    from estructo.modelo import croqui_trelica as cq
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista_trabalho import quadro_croqui as qc
    from estructo_ui.vista_trabalho.croqui import JanelaCroqui
    aplicar_tema(app)
    projeto, e = _galpao()
    j = JanelaPrincipal(QSettings(tempfile.mktemp(), QSettings.Format.IniFormat))
    j.definir_projeto(projeto)
    w = j.abrir_macro_metalica(cj.TESOURA)
    w.resize(1700, 960)
    QTest.qWait(300)
    w.quadro_3d.olhar(60, 22)
    w.painel.levar({**w.painel.valores(), "altura": 0.60, "painel": 2.0})
    for p in ((0.0, 0.0, 6.0), (12.0, 0.0, 6.0)):
        w.quadro_3d.marcar(p)
    w.painel.botao_aplicar.click()
    d = JanelaCroqui(e, w.macro, w)
    d.resize(1500, 860)
    d.show()
    q = d.quadro
    QTest.qWait(300)

    def foto(nome, janela=d):
        QTest.qWait(300)
        app.primaryScreen().grabWindow(0, *(janela.mapToGlobal(janela.rect().topLeft()).toTuple()), janela.width(), janela.height()).save(str(saida / f"met44b-{nome}.png"))

    def mover(ponto, botao=Qt.MouseButton.NoButton):
        p = q.na_tela(ponto)
        app.sendEvent(q, QMouseEvent(QEvent.Type.MouseMove, p, QPointF(q.mapToGlobal(p)), Qt.MouseButton.NoButton, botao, Qt.KeyboardModifier.NoModifier))
        return p.toPoint()

    def clicar(ponto):
        QTest.mouseClick(q, Qt.MouseButton.LeftButton, pos=mover(ponto))

    def arrastar(de, para, solta=True):
        QTest.mousePress(q, Qt.MouseButton.LeftButton, pos=mover(de))
        mover(((de[0] + para[0]) / 2, (de[1] + para[1]) / 2), Qt.MouseButton.LeftButton)
        p = mover(para, Qt.MouseButton.LeftButton)
        if solta:
            QTest.mouseRelease(q, Qt.MouseButton.LeftButton, pos=p)
        return p
    clicar((3.0, 0.90))
    foto("1-aberto")
    p = arrastar((6.0, 1.20), (6.02, 1.95), solta=False)
    foto("2-cumeeira-arrastada")
    QTest.mouseRelease(q, Qt.MouseButton.LeftButton, pos=p)
    arrastar((-0.5, -0.5), (12.5, 2.5))
    q.selecao = frozenset(k for k in q.selecao if k[0] in "MD" and not d.croqui.barras[k].travada)
    d.acoes[qc.APAGAR].trigger()
    d.espacos.setValue(8)
    d.botao_dividir.click()
    clicar((0.0, 0.0))
    mover((12.0, 0.0))
    foto("9-dividindo-entre-dois-pontos")
    clicar((12.0, 0.0))
    d.usar(qc.APAGAR)
    mover((3.0, 0.0))
    foto("10-apagar-no")
    d.usar(qc.INVERTER)
    for k in ("D2", "D3"):
        clicar(tuple((x + y) / 2 for x, y in zip(*d.croqui.barras[k].pontas)))
    foto("11-invertendo-duas-diagonais")
    d.usar(qc.SELECIONAR)
    q.selecao = frozenset(k for k, b in d.croqui.barras.items() if k[0] in "MD" and min(x[0] for x in b.pontas) > 5.99 and max(x[0] for x in b.pontas) > 6.01)
    d.apagar()
    arrastar((-0.5, -0.5), (6.3, 2.5))
    d.usar(qc.ESPELHAR)
    mover((6.0, 0.0))
    foto("12-espelhar")
    clicar((6.0, 0.0))
    d.usar(qc.SELECIONAR)
    d.usar(qc.SELECIONAR)
    arrastar((4.5, 0.4), (5.1, 0.4))
    d.usar(qc.COTA)
    for p in ((0.0, 0.0), (1.5, 0.0), (0.75, -0.75), (1.5, 0.0), (3.0, 0.0), (2.2, -0.75)):
        q.marcar(p)
    d.usar(qc.COTA_ANGULAR)
    for p in ((0.0, 0.60), (6.0, 1.95), (2.0, 0.60), (2.6, 0.60)):
        q.marcar(p)
    d.usar(qc.DISTANCIA)
    q.marcar((9.0, 0.0))
    q.marcar((10.5, 0.9375))
    foto("3-medidas-e-cotas")
    d.acoes[qc.BARRA].trigger()
    foto("7-tipo-da-barra")
    d.tipos.close()
    d.desenhar_barra(cq.MONTANTE)
    mover((6.9, cq.altura_em(d.croqui.barras["BS2"], 6.9)))
    foto("8-montante-de-um-clique")
    clicar((6.9, cq.altura_em(d.croqui.barras["BS2"], 6.9)))
    mover((11.0, 0.05))
    foto("13-diagonal-partida")
    d.desfazer()
    d.desenhar_barra(cq.DIAGONAL)
    q.marcar((6.0, 0.0))
    mover((8.2, 1.45))
    foto("4-desenhando-fora-do-no")
    clicar((8.2, 1.45))
    d.usar(qc.SELECIONAR)
    foto("5-atencao")
    d.accept()
    w._lancar_macro(d.resultado())  # noqa: SLF001
    foto("6-no-3d", w)
    print([(c.nome, len(c.barras), bool(c.croqui)) for c in e.conjuntos_metalicos], d.aviso.text())


if __name__ == "__main__":
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    main(pasta)
    sys.stdout.flush()
    os._exit(0)
