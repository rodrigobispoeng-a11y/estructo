"""Capturas da MET.20n (bases vizinhas na mesma fundação): xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20n.py <pasta>.

O galpão dos testes, sem dados de obra: dois pilares a 80 cm um do outro na mesma sapata, com chumbadores químicos."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]


def main(pasta: str) -> None:
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    from test_ligacoes_do_projeto_met29 import galpao
    app = QApplication.instance() or QApplication([])
    from estructo.aplicacoes import ligacoes_do_projeto as lj
    from estructo.modelo import elementos as el
    from estructo.modelo import ligacoes_projeto as lgp
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    saida = Path(pasta)
    saida.mkdir(parents=True, exist_ok=True)
    g = galpao()
    e = g.e
    a, b = e.pilares[:2]
    b.x, b.y = a.x, a.y + 0.8
    e.pavimentos[0].sapatas.append(el.Sapata(nome="S1", origem=(a.x, a.y + 0.4), contorno=[(-0.8, -1.2), (0.8, -1.2), (0.8, 1.2), (-0.8, 1.2)], altura=0.6, altura_borda=0.6,
                                             pilares=[a.id, b.id], fck=30.0))
    j = JanelaPrincipal()
    j.definir_projeto(g.projeto)
    lida = j.ligacoes.leitura(com_esforcos=False)
    dos = [x for x in lida.lugares if x.no == lgp.BASE and x.pecas[0] in (a.id, b.id)]
    x = lj.nova(lida, dos)
    x.entrada["casos"], x.origem = {"ELU 1": [60.0, 0.0, -20.0, 0.0, 25.0, 0.0]}, lgp.DIGITADOS
    j.ligacoes.guardar(x)
    calc = j.ligacoes.abrir(x.id).calc
    calc.resize(1700, 960)
    calc.calcular()
    calc.abas.setCurrentWidget(calc._tabelas["Concreto"])
    calc.raise_()
    QTest.qWait(1500)
    app.primaryScreen().grabWindow(calc.winId()).save(str(saida / "MET.20n-vizinhas.png"))
    j.ligacoes.fechar()


if __name__ == "__main__":
    main(sys.argv[1])
