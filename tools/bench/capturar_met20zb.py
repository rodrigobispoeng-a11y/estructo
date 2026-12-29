"""MET.20zb: a base com a travessa rasgada, calculada: na calculadora e no detalhe.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20zb.py <pasta de saída>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests"), str(RAIZ / "tools" / "bench")]


def main(saida: Path) -> None:
    import numpy as np
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from test_base_nao_verificada_met20z import _dimensionada
    from test_no_na_base_met20r import _leitura

    from estructo.aco import ligacao_reforcos as rf
    from estructo.aco import ligacao_tipos as lt
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.aplicacoes import nos_na_base as nb
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_ligacao_metalica as clm
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida.mkdir(parents=True, exist_ok=True)
    o = _dimensionada(rf.TRAVESSAS)
    o.no()
    x = lj.reler(_leitura(o.p, o.e), o.e.ligacoes_projeto[0], mudam_os_nos=True)
    # 100 kN de tração na barra e 35 kN de compressão no pilar: a reação é a soma, na face de baixo da placa
    p = lj.gd.ler(x.entrada)
    b = p.nos[0].barras[0]
    F = 100.0 * np.array(b.direcao)
    x.entrada["casos"] = {"ELU 1": [*(lt.EIXOS_DA_BASE @ F - (35.0, 0.0, 0.0)), *(lt.EIXOS_DA_BASE @ np.cross(np.array(b.eixo) / 1000 + (0.0, 0.0, p.t_chapa / 1000), F))]}
    nb.guardar(x.entrada, nb.com_forcas(p.nos, {"ELU 1": (100.0,)}))
    x.entrada["cortante"] = "arruelas"
    o.e.ligacoes_projeto = [x]
    j = JanelaPrincipal()
    j.definir_projeto(o.p)
    calc = j.ligacoes.abrir(x.id).calc
    calc.resize(1700, 960)
    print("calculou:", calc.calcular(), calc.erro.text(), calc.faixa.texto.text())
    calc.raise_()
    calc.ver_cargas.setChecked(False)
    calc.ver(clm.USO)
    camera = calc.vista.ren.GetActiveCamera()
    f = camera.GetFocalPoint()
    camera.SetFocalPoint(f[0], f[1], f[2] + 0.2)
    camera.Zoom(1.5)
    calc.abas.setCurrentIndex(next(k for k in range(calc.abas.count()) if calc.abas.tabText(k) == "Soldas"))
    calc.vista.pedir_desenho()
    QTest.qWait(1200)
    app.primaryScreen().grabWindow(calc.winId()).save(str(saida / "met20zb-1-calculadora.png"))
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(Path(sys.argv[1]))
