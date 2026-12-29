"""MET.20z: a base com a travessa rasgada pela chapa de nó sai «Não verificada» na lista das ligações do projeto e na calculadora.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20z_nao_verificada.py <pasta de saída>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_base_nao_verificada_met20z import _dimensionada

    from estructo.aco import ligacao_reforcos as rf
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.ligacoes_do_projeto import JanelaLigacoesDoProjeto
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)
    o = _dimensionada(rf.TRAVESSAS)
    o.no(na_base=False)
    j = JanelaPrincipal()
    j.definir_projeto(o.p)
    calc = j.ligacoes.abrir(o.e.ligacoes_projeto[0].id).calc
    calc.resize(1700, 960)
    calc.calcular()
    calc.raise_()
    calc.vista.pedir_desenho()
    QTest.qWait(1200)
    app.primaryScreen().grabWindow(calc.winId()).save(str(saida / "met20z-3-nao-verificada-calculadora.png"))
    lista = JanelaLigacoesDoProjeto(j.ligacoes)
    lista.resize(1300, 420)
    lista.show()
    QTest.qWait(500)
    lista.grab().save(str(saida / "met20z-4-nao-verificada-lista.png"))
    lista.close()
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
