"""MET.20za: o aproveitamento na calculadora com a ponta da barra fora da conta e a força em cada chumbador, na base com chapa de nó da MET.20r.

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20za.py <arquivo.png>"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(arquivo: str) -> None:
    from capturar_met21b import galpao
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.aplicacoes import nos_na_base as nb
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import calculadora_ligacao_metalica as clm
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    p, e = galpao()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    pe = next(q.id for q in e.pilares if q.nome == "P1")
    x = lj.nova(lida := j.ligacoes.leitura(com_esforcos=False), [q for q in lida.lugares if q.no == lgp.BASE and q.pecas[0] == pe])
    x.entrada["casos"], x.origem = {"ELU 1": [-16.8, 67.4, 0.0, 0.0, 0.0, -5.7]}, lgp.DIGITADOS
    nb.guardar(x.entrada, nb.com_forcas(lj.gd.ler(x.entrada).nos, {"ELU 1": (80.0,)}))
    x.entrada["cortante"] = "arruelas"
    j.ligacoes.guardar(x)
    calc = j.ligacoes.abrir(x.id).calc
    calc.resize(1700, 960)
    calc.calcular()
    calc.raise_()
    calc.ver_cargas.setChecked(False)
    calc.ver(clm.USO)
    calc.ver_forcas.setChecked(True)
    camera = calc.vista.ren.GetActiveCamera()
    foco = camera.GetFocalPoint()
    camera.SetFocalPoint(foco[0], foco[1], foco[2] + 0.2)
    camera.Zoom(1.5)
    calc.vista.pedir_desenho()
    QTest.qWait(1200)
    app.primaryScreen().grabWindow(calc.winId()).save(arquivo)
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
