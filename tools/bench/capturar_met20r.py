"""MET.20r: a base com a chapa de nó do contraventamento na calculadora, no galpão da MET.21b.
As folhas com seis chumbadores saem de `capturar_met22b.py` (`tubo seis`).

xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20r.py <pasta>"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def main(pasta: str) -> None:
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
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    p, e = galpao()
    j = JanelaPrincipal()
    j.definir_projeto(p)
    lida = j.ligacoes.leitura(com_esforcos=False)
    ids = {q.id for q in e.pilares if q.nome in ("P1", "P4")}
    x = lj.nova(lida, [q for q in lida.lugares if q.no == lgp.BASE and q.pecas[0] in ids])
    # a diagonal com 80 kN de tração, 32,65° com a horizontal, e 60 kN de permanente no pilar
    x.entrada["casos"], x.origem = {"ELU 1": [-16.8, 67.4, 0.0, 0.0, 0.0, -5.7]}, lgp.DIGITADOS
    nos = lj.gd.ler(x.entrada).nos
    nb.guardar(x.entrada, nb.com_forcas(nos, {"ELU 1": (80.0,)}))
    x.entrada["cortante"] = "arruelas"
    j.ligacoes.guardar(x)
    calc = j.ligacoes.abrir(x.id).calc
    calc.resize(1700, 960)
    calc.calcular()
    calc.raise_()
    QTest.qWait(1500)
    app.primaryScreen().grabWindow(calc.winId()).save(str(saida / "MET.20r-base-com-chapa-de-no.png"))
    calc.ver(clm.VON_MISES)                                 # de perto, com o campo e a deformada ampliada
    calc.deformada.setCurrentIndex(calc.deformada.findData(clm.AMPLIADA))
    camera = calc.vista.ren.GetActiveCamera()
    foco = camera.GetFocalPoint()
    camera.SetFocalPoint(foco[0], foco[1], foco[2] + 0.25)
    camera.Zoom(1.8)
    calc.vista.pedir_desenho()
    QTest.qWait(800)
    app.primaryScreen().grabWindow(calc.winId()).save(str(saida / "MET.20r-chapa-inteira-na-deformada.png"))
    calc.modos.setCurrentIndex(0)
    calc.escolher_item(clm.ESFORCOS_ITEM)
    QTest.qWait(500)
    app.primaryScreen().grabWindow(calc.winId()).save(str(saida / "MET.20r-forca-na-tabela-de-casos.png"))
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
