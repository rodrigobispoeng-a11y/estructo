"""MET.28r2: «Travada contra a torção» na viga U com chapa de topo e soldada: a opção e o resultado, livre e travada.

xvfb-run -a -s "-screen 0 1920x1200x24" python tools/bench/capturar_met28r2.py <pasta de saída>"""
import sys
from dataclasses import replace
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_viga_u_e_tubo_de_topo_met28m import U8, _p

    from estructo.aco import ligacao_tipos as lt
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)
    for k, (tipo, travada) in enumerate(((lt.TOPO, False), (lt.TOPO, True), (lt.SOLDADA, False), (lt.SOLDADA, True)), 1):
        c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
        c.resize(1700, 960)
        c.show()
        c.abrir_dados(replace(_p(U8, tipo), travada=travada, elemento=35.0), 5.0, 6.0)
        c.calcular()
        QTest.qWait(1500)
        c.vista.girar(0)                                      # sem gerenciador de janelas, a tela guarda o quadro anterior
        QTest.qWait(400)
        app.primaryScreen().grabWindow(c.winId()).save(str(saida / f"met28r2-{k}-{tipo}-{'travada' if travada else 'livre'}.png"))
        if (tipo, travada) == (lt.TOPO, True):
            c.modos.setCurrentIndex(0)
            c.travada.setFocus()
            QTest.qWait(600)
            app.primaryScreen().grabWindow(c.winId()).save(str(saida / "met28r2-0-opcao.png"))
        c.close()
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    c.resize(1700, 960)
    c.show()
    p = replace(_p(U8), elemento=35.0)
    c.abrir_dados(replace(p, outra=replace(p, pilar=None, travada=True)), 5.0, 6.0)
    c.calcular()
    QTest.qWait(1500)
    c.vista.girar(0)
    QTest.qWait(400)
    app.primaryScreen().grabWindow(c.winId()).save(str(saida / "met28r2-5-dois-lados.png"))
    c.close()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
